"""Local photo research for the Strait model revisions, stored outside Git."""
import strait_refs as refs
from strait_sources import OUT
from concurrent.futures import ThreadPoolExecutor
import json
PAGES={}
GROUPS={}
for line in """US001 US002 TW026 M1_Abrams
US005 US006 US009 US084 M2_Bradley
US010 US011 US012 US013 US014 US015 US031 US185 Stryker
US019 US082 US086 US096 US143 US148 Joint_Light_Tactical_Vehicle
US021 US022 TW042 TW043 M109_howitzer
US023 M270_Multiple_Launch_Rocket_System
US025 TW046 M142_HIMARS
US026 US027 US028 TW049 MIM-104_Patriot
US029 TW055 NASAMS
US030 TW053 AN/TWQ-1_Avenger
US032 Centurion_C-RAM
US033 US034 TW056 Boeing_AH-64_Apache
US035 Bell_AH-1Z_Viper
US036 US163 MH-6_Little_Bird
US037 US100 US156 US165 US166 TW059 Sikorsky_UH-60_Black_Hawk
US039 Bell_UH-1Y_Venom
US041 US101 US157 TW060 Boeing_CH-47_Chinook
US042 US158 Sikorsky_CH-53K_King_Stallion
US043 Lockheed_Martin_F-22_Raptor
US044 US048 Lockheed_Martin_F-35_Lightning_II
US045 Boeing_F-15EX_Eagle_II
US046 TW061 TW062 General_Dynamics_F-16_Fighting_Falcon
US047 Lockheed_Martin_F-35B_Lightning_II
US049 Boeing_F/A-18E/F_Super_Hornet
US050 Boeing_EA-18G_Growler
US051 McDonnell_Douglas_F-15E_Strike_Eagle
US053 Lockheed_AC-130
US055 Northrop_B-2_Spirit
US056 Rockwell_B-1_Lancer
US057 Boeing_B-52_Stratofortress
US058 General_Atomics_MQ-9_Reaper
US059 General_Atomics_MQ-1C_Gray_Eagle
US060 Northrop_Grumman_RQ-4_Global_Hawk
US062 Sea_Hunter
US064 US065 Arleigh_Burke-class_destroyer
US066 Zumwalt-class_destroyer
US069 Independence-class_littoral_combat_ship
US076 US090 US144 Armored_Multi-Purpose_Vehicle
US077 US087 US191 Amphibious_Combat_Vehicle
US078 TW035 Assault_Amphibious_Vehicle
US080 US085 US088 US089 US142 US147 TW002 TW006 TW037 TW038 TW039 Humvee
US091 M1064_mortar_carrier
US094 Navy_Marine_Expeditionary_Ship_Interdiction_System
US095 Indirect_Fire_Protection_Capability
US103 US159 US164 Bell_Boeing_V-22_Osprey
US108 Riverine_Command_Boat
US109 Landing_Craft_Air_Cushion
US110 Landing_Craft_Utility
US145 US188 US189 US190 LAV-25
US146 TW007 Forward_operating_base
US149 Family_of_Medium_Tactical_Vehicles
US150 US152 Heavy_Expanded_Mobility_Tactical_Truck
US151 Palletized_Load_System
US153 US155 Medium_Tactical_Vehicle_Replacement
US154 M992_Field_Artillery_Ammunition_Support_Vehicle
US161 US162 US193 Lockheed_Martin_C-130J_Super_Hercules
US168 L3Harris_EA-37B_Compass_Call
US169 Boeing_RC-135
US172 TW066 Northrop_Grumman_E-2_Hawkeye
US173 Long-Range_Hypersonic_Weapon
US174 Typhon_missile_system
US175 US176 TW070 Sikorsky_SH-60_Seahawk
US177 Boeing_P-8_Poseidon
US178 Northrop_Grumman_MQ-4C_Triton
US179 AeroVironment_RQ-20_Puma
US180 Boeing_Insitu_ScanEagle
US181 FPV_drone
US183 US184 AeroVironment_Switchblade
US192 Terminal_High_Altitude_Area_Defense
US194 Boeing_C-17_Globemaster_III
US195 Boeing_KC-135_Stratotanker
US196 San_Antonio-class_amphibious_transport_dock
US201 Legend-class_cutter
US202 Ticonderoga-class_cruiser
TW003 TW031 TW032 TW040 TW041 CM-21_armored_vehicle
TW004 TW033 TW034 CM-32_Armoured_Vehicle
TW005 M35_series_2%C2%BD-ton_6%C3%976_cargo_truck
TW027 M60_tank
TW028 TW029 CM-11_Brave_Tiger
TW030 M41_Walker_Bulldog
TW036 Cadillac_Gage_Commando
TW044 M110_howitzer
TW045 Thunderbolt-2000
TW047 Hsiung_Feng_II
TW048 Hsiung_Feng_III
TW050 TW051 Sky_Bow
TW052 Sky_Sword_II
TW054 MIM-72_Chaparral
TW057 Bell_AH-1_SuperCobra
TW058 Bell_OH-58_Kiowa
TW063 Dassault_Mirage_2000
TW064 AIDC_F-CK-1_Ching-kuo
TW065 Lockheed_C-130_Hercules
TW067 Lockheed_P-3_Orion
TW068 NCSIST_Cardinal
TW069 NCSIST_Albatross
TW071 Kidd-class_destroyer
TW072 Cheng_Kung-class_frigate
TW073 La_Fayette-class_frigate
TW074 Tuo_Chiang-class_corvette
TW075 Kuang_Hua_VI-class_missile_boat
TW076 Yushan-class_landing_platform_dock
TW077 Panshih-class_fast_combat_support_ship
ST120 AIM-120_AMRAAM
ST9 AIM-9_Sidewinder
ST65 AGM-65_Maverick
ST88 AGM-88_HARM
ST158 AGM-158_JASSM
ST114 AGM-114_Hellfire
ST84 Harpoon_(missile)
ST39 GBU-39_Small_Diameter_Bomb
ST12 GBU-12_Paveway_II
ST32 Joint_Direct_Attack_Munition
ST82 Mark_82_bomb
STTC Sky_Sword_I
STMI MICA_(missile)
STMA R.550_Magic
ST16 RIM-116_Rolling_Airframe_Missile
STNS Naval_Strike_Missile
ST179 AGM-179_JAGM
ST70 Hydra_70
STK AN/ALQ-99
STT Drop_tank
TWARM Republic_of_China_Army
TWMAR Republic_of_China_Marine_Corps
USARM United_States_Army
USMAR United_States_Marine_Corps
USSOF United_States_Army_Special_Forces
USREC United_States_Army_Rangers""".splitlines():
    *codes,title=line.split()
    key=next((k for k,t in refs.PAGES.items() if t==title),codes[0])
    PAGES[key]=title
    for c in codes: GROUPS[c]=key
EXTRA=dict(CGK='USS_Kidd_(DDG-993)',NM='Naval_Strike_Missile',IFPC='AIM-9_Sidewinder',TW003='M113_armored_personnel_carrier',TW047='Hsiung_Feng_III',TW057='Bell_AH-1_Cobra',TW068='National_Chung-Shan_Institute_of_Science_and_Technology',TW069='NCSIST_Chung_Shyang_II',ST65='AGM-65',ST88='AGM-88',ST84='AGM-84_Harpoon',ST32='GBU-31',STMA='Magic_(missile)',ST70='Hydra_70_rocket',STT='Drop_tank_(aeronautics)',JS='AGM-154_Joint_Standoff_Weapon',A7='AIM-7_Sparrow',MK='Mark_84_bomb',A6='AIM-54_Phoenix',TOW='BGM-71_TOW',MIL='United_States_Army_infantry',ROC='Republic_of_China_Army_Special_Forces_Command',NSEA='United_States_Navy_SEALs')
if __name__=='__main__':
    refs.PAGES.update(PAGES)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(refs.page,PAGES))
        refs.PAGES.update(EXTRA)
        list(pool.map(refs.page,EXTRA))
