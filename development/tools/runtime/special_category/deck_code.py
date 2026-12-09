"""Read retail 131544 deck codes without starting or modifying the game.

C0B760 writes a 26-bit header, then 36-bit two-transport, 25-bit transport,
and 14-bit standalone card records. Unit categories are resolved from IDs.
"""
import argparse
import base64
import binascii
import json


def decode(code):
    code=code.strip()
    if not code.startswith('@'):
        raise ValueError('Expected an @ deck code')
    try:
        data=base64.b64decode(code[1:]+'='*((-len(code[1:]))%4),validate=True)
    except (ValueError,binascii.Error) as error:
        raise ValueError('Invalid deck-code base64') from error
    bits=''.join(f'{byte:08b}' for byte in data)
    position=0
    def take(size):
        nonlocal position
        if position+size>len(bits):raise ValueError('Truncated deck-code record')
        value=int(bits[position:position+size],2)
        position+=size
        return value
    result=dict(faction=take(2),country=take(5),coalition=take(5),
                specialization=take(3),era=take(2))
    double_count,transport_count=take(4),take(5)
    cards=[]
    def card(transports):
        row=dict(veterancy=take(3),unit=take(11))
        if transports:row['transport']=take(11)
        if transports==2:row['supertransport']=take(11)
        cards.append(row)
    for _ in range(double_count):card(2)
    for _ in range(transport_count):card(1)
    while len(bits)-position>=14:card(0)
    if '1' in bits[position:]:raise ValueError('Nonzero padding after final record')
    result['cards']=cards
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('code')
    print(json.dumps(decode(parser.parse_args().code),indent=2))
