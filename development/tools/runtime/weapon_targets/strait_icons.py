"""Allied tactical weapon artwork. Each coordinate is on the 132 x 50 UI grid."""

FAMILIES = {
    "M4A1":"M4A1", "T91":"T91", "M27":"M27 IAR", "T65K2":"T65K2", "Mk18":"Mk 18",
    "M110A1":"M110A1", "Mk22":"Mk 22", "T93":"T93 7.62mm",
    "M240":"M240|M240 7.62mm", "M240L":"M240L", "M249":"M249", "T75":"T75 5.56mm",
    "M2HB":"M2HB 12.7mm|M2HB", "M3P":"M3P 12.7mm", "Mk19":"Mk 19|Mk 19 40mm",
    "M32":"M32 MGL", "BREACH":"BREACH", "AT4":"AT4|AT4 CS", "SMAW":"SMAW Mk 153",
    "M72":"M72A7|M72A2|M72 66mm", "Kestrel":"Kestrel 66mm",
    "M256":"M256 120mm APFSDS|M256 120mm MP|M1028 120mmCAN",
    "M68":"M68A1 105mm APFSDS|M68A1 105mm MP|M68 105mm APFSDS|M68 105mm MP",
    "M32K1":"M32K1 76mm AP|M32K1 76mm HE", "M102":"M102 105mm HE",
    "M242":"M242 25mm AP|M242 25mm HE", "M230":"M230 30mm AP|M230 30mm HE",
    "Mk44":"Mk 44 30mm AP|Mk 44 30mm HE|GAU-23/A 30mm", "XM813":"XM813 30mm AP|XM813 30mm HE",
    "M914":"M914 30mm", "DEFA554":"DEFA 554 30mm",
    "M134":"M134|M134 7.62mm", "M61A1":"M61A1 20mm", "M61A2":"M61A2 20mm",
    "M197":"M197 20mm", "GAU22":"GAU-22/A 25mm", "Phalanx":"Mk 15 Phalanx 20mm|Centurion 20mm",
    "Mk45":"Mk 45 127mm", "Mk110":"Mk 110 57mm", "OTO76":"OTO 76mm", "Mk46":"Mk 46 30mm",
    "M120":"120mm MORTAR HE", "M252":"81mm MORTAR HE", "M30":"107mm MORTAR HE",
    "MILLUM":"120mm ILLUM|107mm ILLUM|81mm ILLUM", "M155":"155mm HE", "M203":"203mm HE",
    "MSMK":"155mm SMK (HC/RP)", "SB300":"Switchblade 300", "SB600":"Switchblade 600",
}
ICONS={n:k for k,v in FAMILIES.items() for n in v.split('|')}


def profile(k,rect,poly,line,oval,scope,handle,bipod,vents,brake,stock):
    if k in ('M4A1','T91','M27','T65K2','Mk18','M110A1','T93','Mk22'):
        sniper=k in ('Mk22','T93','M110A1')
        fixed=k in ('T65K2','T93')
        short=k=='Mk18'
        if fixed:poly(5,18,38,18,42,24,6,34)
        else:
            rect(5,18,39,22)
            poly(6,16,27,16,29,22,10,31,6,31)
            line(11,24,20,21)
        rect(35,16,65,26)
        handle(40,25,12)
        length={'T91':91,'M27':101,'M4A1':86,'T65K2':99,'Mk18':84,'Mk22':96,'T93':86,'M110A1':96}[k]
        tip=111 if short else 126
        rect(62,18,length,24)
        rect(length,19,tip,21)
        rect(tip-(17 if short or k=='Mk22' else 7),18,tip,22)
        vents(66,20,4 if short else (length-67)//4)
        if sniper:
            scope(35,10,36 if k!='M110A1' else 30)
            rect(54,25,64,35)
            bipod(length-6,23)
            if k=='Mk22':brake(114,20,12,4)
            if k=='T93':line(25,18,36,15,56,15,w=2,c=255)
        else:
            poly(54,24,63,24,66,34,71,41,62,44,58,37)
            line(59,28,64,39)
            if k in ('T65K2','T91'):
                poly(36,16,40,10,58,10,61,16)
                rect(42,12,55,15,0)
            else:scope(43,10,17 if not short else 12)
            if k in ('T65K2','M4A1'):poly(length-5,18,length-1,9,length+2,19)
            if k=='M27':bipod(91)
            if k in ('Mk18','T91'):rect(76,24,80,33)
        line(47,21,58,21)
    elif k in ('T75','M249','M240','M240L','M2HB','M3P','Mk19'):
        heavy=k in ('M2HB','M3P','Mk19')
        if heavy:
            rect(10,15,55,28)
            rect(6,15,10,31)
            rect(18,12,49,16)
            rect(17,22,25,24,0)
            if k=='Mk19':
                rect(13,15,63,32)
                rect(63,18,93,28)
                rect(93,19,114,25)
                rect(109,17,115,27)
                vents(68,21,5)
                line(37,31,26,43,56,43,42,31,w=3,c=255)
            else:
                rect(55,17,79,25)
                vents(57,20,5)
                rect(79,19,126,23)
                rect(74,16,80,26)
                rect(33,28,47,34)
                if k=='M3P':rect(116,17,126,25)
                else:line(9,13,10,10,21,10,23,14,w=2,c=255)
        else:
            stock(6,21,32)
            rect(35,15,72,25)
            handle(38,24)
            rect(72,18,121,21)
            end={'M240':100,'M240L':95,'M249':88,'T75':93}[k]
            rect(66,20,end,25)
            rect(119,17,126,22)
            rect(end-1,12,end+2,23)
            vents(70,22,4)
            if k in ('M249','T75'):
                poly(49,23,66,23,68,37,51,39)
                line(54,27,65,27)
            if k=='T75':scope(43,10,19)
            else:line(52,16,58,9,73,9,74,14,w=2,c=255)
            bipod(end-5)
            line(40,18,51,18)
    elif k=='M32':
        stock(6,23,32)
        handle(38,26)
        rect(34,14,93,26)
        oval(63,26,17,14)
        for y in (19,25,31):line(52,y,75,y)
        rect(87,16,118,24)
        rect(83,25,88,38)
        scope(52,9,15)
    elif k=='BREACH':
        line(34,39,88,11,w=5,c=255)
        line(78,8,89,26,w=10,c=255)
        line(45,8,93,39,w=4,c=255)
        poly(34,13,40,4,55,6,49,18)
    elif k in ('AT4','SMAW','M72','Kestrel'):
        h={'M72':4,'AT4':7,'Kestrel':6,'SMAW':8}[k]
        rect(12,23-h,119,23+h)
        for x in (8,116):
            rect(x,21-h,x+6,25+h)
        if k=='SMAW':
            scope(49,10,24)
            handle(58,30)
            rect(44,28,108,33)
            rect(8,13,43,33)
        elif k=='M72':
            rect(11,18,76,28)
            rect(78,13,81,21)
            rect(108,12,110,21)
            rect(52,15,69,19)
        else:
            rect(40,13,83,19)
            rect(91,9,95,20)
            if k=='Kestrel':scope(50,11,21)
            else:poly(7,12,26,16,26,30,7,34)
            handle(65,26)
        for x in (26,32,82,99):line(x,24-h,x,22+h)
    elif k in ('M256','M68','M32K1','M102'):
        h={'M256':5,'M68':4,'M32K1':3,'M102':6}[k]
        rect(9,15,31,34)
        rect(29,17,42,32)
        rect(41,25-h,124,25+h)
        rect(57,23-h,75,27+h)
        for x in (20,34,47,58,73,94,114):line(x,26-h,x,24+h)
        if k=='M32K1':brake(112,25,13,6)
        if k=='M102':rect(8,31,72,37)
        if k=='M256':rect(113,16,121,22)
    elif k in ('M242','M230','Mk44','XM813','M914','DEFA554'):
        end={'M242':48,'M230':65,'Mk44':45,'XM813':53,'M914':60,'DEFA554':69}[k]
        rect(8,16,end,30)
        rect(15,13,end-7,34)
        rect(end,20,124,24)
        rect(end-2,18,end+16,26)
        vents(17,18,6)
        line(17,27,end-6,27)
        if k in ('M230','M914'):
            oval(35,31,12,6)
            rect(13,9,49,16)
        if k=='XM813':rect(58,24,89,28)
        if k!='DEFA554':brake(113,22,12,5)
    elif k in ('M134','M61A1','M61A2','M197','GAU22'):
        end,h,n={'M134':57,'M61A1':49,'M61A2':45,'M197':53,'GAU22':48}[k],8,4
        if k=='M134':h=6
        if k=='M197':n=3
        rect(8,15,end,35)
        rect(15,11,30,39)
        rect(4,20,13,30)
        for i in range(n):
            y=25-h+i*2*h/(n-1)
            rect(end,y-1.2,123,y+1.2)
        for x in [end,72,101,118] if k!='M61A2' else [end,98,118]:
            rect(x-2,23-h,x+2,27+h)
        for x in [17,25,35]:line(x,18,x,32)
        if k=='GAU22':rect(82,14,92,36)
    elif k in ('Phalanx','Mk45','Mk110','OTO76','Mk46'):
        rect(18,39,84,43)
        if k=='Phalanx':
            oval(47,14,11)
            rect(36,14,58,36)
            rect(26,25,69,41)
            rect(67,28,117,32)
            for x in (71,90,111):rect(x,27,x+3,33)
            line(37,22,58,22)
            line(34,26,34,38)
        else:
            if k=='OTO76':
                oval(46,29,31,17)
                rect(15,29,76,40)
            elif k=='Mk45':poly(16,41,16,23,28,10,57,10,72,29,72,40)
            elif k=='Mk110':poly(12,39,23,15,51,11,71,30,71,39)
            else:
                rect(23,20,72,40)
                oval(35,17,9)
                rect(48,11,64,21)
                line(50,16,60,16)
            line(52,28,124,13,w=3 if k in ('Mk46','Mk110') else 4.5,c=255)
            line(41,15,41,37)
            line(54,30,63,28)
    elif k in ('M120','M252','M30'):
        width={'M120':10,'M252':6,'M30':8}[k]
        rect(36,40,65,44)
        line(50,39,95,7,w=width,c=255)
        line(76,22,84,42,89,42,w=2,c=255)
        line(79,18,95,42,99,42,w=2,c=255)
        line(65,16,79,27,w=3,c=255)
        line(87,7,94,16,w=2,c=255)
    elif k in ('MILLUM','MSMK','M155','M203'):
        r=10 if k=='M203' else 7
        poly(17,25-r,88,25-r,100,26-r,117,25,100,24+r,88,25+r,17,25+r)
        for x in (25,29,85):line(x,26-r,x,24+r)
        if k=='MILLUM':
            for i in range(6):
                line(61+9*i,14,58+10*i,7,w=1.6,c=255)
                line(61+9*i,36,58+10*i,43,w=1.6,c=255)
        if k=='MSMK':
            for x,y in [(21,17),(12,15),(11,26),(15,33),(24,31)]:oval(x,y,6)
    elif k in ('SB300','SB600'):
        span=15 if k=='SB300' else 19
        rect(17,22,111,28)
        oval(111,25,7,3)
        for x in (33,83):
            poly(x-4,25-span,x+3,25-span,x+7,25+span,x,25+span)
        rect(12,17,15,33)
    else:
        raise KeyError(k)
