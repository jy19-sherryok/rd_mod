"""Print an importable Chinese ground-only opponent deck for sensor tests.

No player profile is edited. Import through the game's normal Deck screen.
The deck deliberately excludes aircraft, helicopters, AA and reconnaissance.
"""
import base64,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from special_category.deck_code import decode

def code():
    # Retail serializer IDs: rifle squads with Type 63 transports; BJ212 CV,
    # supply truck, five tank cards, SU-100 and WZ-504 tank destroyers.
    transported=[(1,114,349),(1,622,349)]
    standalone=[(1,119),(1,257),(1,343),(1,344),(1,354),(1,360),(1,361),(1,254),(1,401)]
    bits=''.join(f'{v:0{n}b}' for v,n in [(1,2),(4,5),(13,5),(7,3),(2,2),(0,4),(len(transported),5)])
    for vet,unit,transport in transported:bits+=f'{vet:03b}{unit:011b}{transport:011b}'
    for vet,unit in standalone:bits+=f'{vet:03b}{unit:011b}'
    bits+='0'*(-len(bits)%8)
    result='@'+base64.b64encode(bytes(int(bits[i:i+8],2) for i in range(0,len(bits),8))).decode()
    assert len(decode(result)['cards'])==len(transported)+len(standalone)
    return result

if __name__=='__main__':print(code())
