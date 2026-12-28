using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using Org.BouncyCastle.Crypto.Digests;

// 131544 ESAV. Preserve the complete options graph, including opaque values.
// Never decode the strings table or log player data. Accept only the known layout.
internal static class RetailProfile {
    static void Check(bool ok) {
        if(!ok)throw new InvalidDataException("无法安全保留此档案的设置。原档未重置，请保留备份。");
    }
    static int U(byte[] b,int p) {return BitConverter.ToInt32(b,p);}
    static int Big(byte[] b,int p) {return System.Net.IPAddress.NetworkToHostOrder(U(b,p));}
    static void Set(byte[] b,int p,int n) {BitConverter.GetBytes(n).CopyTo(b,p);}
    static void BE(byte[] b,int p,int n) {Set(b,p,System.Net.IPAddress.HostToNetworkOrder(n));}
    static string Text(byte[] b,int p,int n) {return Encoding.ASCII.GetString(b,p,n).TrimEnd('\0');}
    static byte[] Part(byte[] b,int off,int size) {
        Check(size>=0 && off>=0 && off<=b.Length-size);
        var r=new byte[size];Buffer.BlockCopy(b,off,r,0,size);return r;
    }
    static List<string> Names(byte[] b,bool props) {
        var a=new List<string>();
        for(int i=0;i<b.Length;) {
            int n=U(b,i);Check(n>0 && n<=256);
            a.Add(Text(b,i+4,n));i+=4+n+(props?4:0);Check(i<=b.Length);
        }
        return a;
    }
    const int Start=149;
    // ESAV v1 stores the SHA-224 of the complete chunk stream after its header.
    static byte[] Checksum(byte[] input) {
        var digest=new Sha224Digest();
        digest.BlockUpdate(input,40,input.Length-40);
        byte[] sum=new byte[digest.GetDigestSize()];
        digest.DoFinal(sum,0);
        return sum;
    }
    static byte[] Inflate(byte[] input) {
        Check(input.Length>Start+46 && Text(input,0,4)=="ESAV" && Big(input,4)==1 &&
              Big(input,8)==input.Length && Text(input,40,4)=="sahe" && Big(input,48)==58 &&
              Text(input,114,4)=="sama" && Big(input,122)==input.Length-130 &&
              Text(input,138,7)=="Profile" && U(input,145)==input.Length-Start &&
              Text(input,Start,4)=="EUG0" && Text(input,Start+8,4)=="CNDF" && input[Start+44]==120);
        Check(Part(input,12,28).SequenceEqual(Checksum(input)));
        int len=U(input,Start+32);
        Check(len>=80 && len<=64*1024*1024 && U(input,Start+40)==len-40);
        byte[] b=new byte[len];Buffer.BlockCopy(input,Start,b,0,40);
        using(var stream=new MemoryStream(input,Start+46,input.Length-Start-46))
        using(var z=new DeflateStream(stream,CompressionMode.Decompress)) {
            for(int i=40;i<len;) {int n=z.Read(b,i,len-i);Check(n>0);i+=n;}
            Check(z.ReadByte()<0);
        }
        return b;
    }
    static byte[] Pack(byte[] original,byte[] body) {
        using(var stream=new MemoryStream())using(var w=new BinaryWriter(stream)) {
            w.Write(original,0,Start);w.Write(body,0,40);w.Write(body.Length-40);
            w.Write((byte)120);w.Write((byte)156);
            using(var z=new DeflateStream(stream,CompressionMode.Compress,true))z.Write(body,40,body.Length-40);
            uint a=1,b=0;
            for(int i=40;i<body.Length;i++){a=(a+body[i])%65521;b=(b+a)%65521;}
            w.Write(System.Net.IPAddress.HostToNetworkOrder((int)((b<<16)|a)));
            byte[] result=stream.ToArray();
            BE(result,8,result.Length);BE(result,122,result.Length-130);Set(result,145,result.Length-Start);
            Checksum(result).CopyTo(result,12);
            Check(Inflate(result).SequenceEqual(body));
            return result;
        }
    }
    internal static byte[] Reset(byte[] input) {
        byte[] ndf=Inflate(input);
        int toc=U(ndf,16);
        Check(toc>=40 && Text(ndf,toc,4)=="TOC0" && U(ndf,toc+4)==9 && toc+224==ndf.Length);
        var sections=new Dictionary<string,byte[]>();
        var order=new List<string>();
        for(int i=toc+8;i<ndf.Length;i+=24) {
            string name=Text(ndf,i,8);
            int start=U(ndf,i+8),size=U(ndf,i+16);
            Check(U(ndf,i+12)==0 && U(ndf,i+20)==0 && start>=40 && start<=toc-size);
            sections.Add(name,Part(ndf,start,size));order.Add(name);
        }
        var types=Names(sections["CLAS"],false);
        var props=Names(sections["PROP"],true);
        int decks=props.IndexOf("PlayerDecksNew"),values=props.IndexOf("Values");
        Check(types[0]=="TPlayerProfileRTTIWargame" && types[1]=="TOptionsConfig" &&
              types[2]=="TWargamePlayerShowRoomDecks" && props[0]=="Version" &&
              props[1]=="Options" && props[2]=="Name" && props[3]=="UserTrackingId" &&
              decks>3 && values>decks &&
              sections["TOPO"].Length==4 && U(sections["TOPO"],0)==0 &&
              sections["CHNK"].Length==8 && sections["EXPR"].Length==0);
        byte[] objs=sections["OBJE"];
        int originalCount=U(sections["CHNK"],4);
        Check(originalCount>=3 && originalCount<=1000000);
        // Object IDs are positional. Only remove the suffix of deck and pack objects.
        var rows=new List<byte[]>();
        int startRow=0;
        for(int i=0;i<=objs.Length-4;i++) {
            if(U(objs,i)!=unchecked((int)0xabababab))continue;
            Check(i>=startRow+4);
            rows.Add(Part(objs,startRow,i-startRow));
            startRow=i+4;i+=3;
        }
        Check(startRow==objs.Length && rows.Count==originalCount);
        var root=rows[0];var options=rows[1];
        Check(U(root,0)==0 && U(root,4)==0 && U(root,8)==3 &&
              U(root,16)==1 && U(root,20)==9 && U(root,24)==unchecked((int)0xbbbbbbbb) &&
              U(root,28)==1 && U(root,32)==1 && U(root,36)==2 && U(root,40)==7 &&
              U(root,48)==3 && U(root,52)==26 && U(rows[2],0)==2 &&
              U(options,0)==1 && U(options,4)==values && U(options,8)==18);
        int count=U(options,12);
        Check(count>0 && count<=4096 && count*24+16==options.Length && rows.Count>=3+count);
        for(int i=0;i<count;i++) {
            int at=16+i*24;
            Check(U(options,at)==7 && U(options,at+8)==9 && U(options,at+12)==unchecked((int)0xbbbbbbbb)
                  && U(options,at+16)==3+i && U(options,at+20)==U(rows[3+i],0)
                  && types[U(rows[3+i],0)].StartsWith("TEugBMutable",StringComparison.Ordinal));
        }
        for(int i=3+count;i<rows.Count;i++) {
            string type=types[U(rows[i],0)];
            Check(type=="TShowRoomNdfDeck" || type=="TShowRoomNdfDeckPack");
        }
        var clean=new byte[92];
        Buffer.BlockCopy(root,0,clean,0,72);
        Set(clean,72,decks);Set(clean,76,9);Set(clean,80,unchecked((int)0xbbbbbbbb));
        Set(clean,84,2);Set(clean,88,2);
        rows[0]=clean;rows[2]=BitConverter.GetBytes(2);
        using(var stream=new MemoryStream())using(var w=new BinaryWriter(stream)) {
            foreach(var row in rows.Take(count+3)) {w.Write(row);w.Write(0xababababu);}
            sections["OBJE"]=stream.ToArray();
        }
        Set(sections["CHNK"],4,count+3);
        sections["IMPR"]=sections["TRAN"]=new byte[0];
        using(var stream=new MemoryStream())using(var w=new BinaryWriter(stream)) {
            w.Write(ndf,0,40);
            byte[] table=Part(ndf,toc,224);
            for(int i=0;i<order.Count;i++) {
                var bytes=sections[order[i]];
                Set(table,16+i*24,(int)stream.Position);Set(table,24+i*24,bytes.Length);
                w.Write(bytes);
            }
            int pos=(int)stream.Position;w.Write(table);
            var output=stream.ToArray();Set(output,16,pos);Set(output,32,output.Length);
            return Pack(input,output);
        }
    }
}
