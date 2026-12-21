"""Strait geometry families. Dimensions in metres are visual targets."""
# Platform, hull length, beam, photo directory
NAVY={
 'KIDD':('TW071',171.6,16.8,'CGK'),'CHENG':('TW072',138.1,13.7,'TW072'),
 'KANG':('TW073',125.,15.4,'TW073'),'TUO':('TW074',60.4,14.,'TWship'),
 'KUANG':('TW075',34.2,7.6,'TWboat'),'YUSHAN':('TW076',153.,23.,'TWland'),
 'PAN':('TW077',196.,25.2,'TWsupply'),'LEGEND':('US201',127.4,16.5,'NSC'),
 'HUNTER':('US062',40.,12.8,'SEA'),'LCAC':('US109',26.4,14.3,'LCAC')}
ARMOR={
 'DRAG':('US010',7.1,2.8,'STRY'),'TOW':('US011',7.,2.8,'STRY'),
 'STRY':('US012',7.,2.8,'STRY'),'SCOUT':('US013',7.,2.8,'STRY'),
 'MCV':('US014',7.,2.8,'STRY'),'STRCV':('US015',7.,2.8,'STRY'),
 'STOUT':('US031',7.3,2.9,'STRY'),'TLS':('US185',7.,2.8,'STRY'),
 'CM32':('TW004',6.8,2.7,'CM32'),'CM33':('TW033',6.8,2.7,'CM32'),
 'CM34':('TW034',6.8,2.7,'CM32'),'ACV':('US077',8.9,3.1,'ACV'),
 'ACV30':('US087',8.9,3.1,'ACV'),'ACVC':('US191',8.9,3.1,'ACV'),
 'AMPV':('US076',6.8,3.6,'AM'),'AMCV':('US144',6.8,3.6,'AM'),
 'AMMC':('US090',6.8,3.6,'AM'),'M992':('US154',9.1,3.2,'US154'),
 'CRAM':('US032',11.,2.6,'US032'),'NMESIS':('US094',6.25,2.55,'NM'),
 'IFPC':('US095',10.1,2.6,'IFPC'),'LRHW':('US173',18.,3.,'LHR'),
 'MRC':('US174',17.6,3.,'MR'),'TBOLT':('TW045',10.9,2.65,'TWml'),
 'HF2':('TW047',10.,2.6,'TW047'),'HF3':('TW048',11.,2.6,'TWh'),
 'TK3':('TW050',12.,2.8,'SAM'),'TK2':('TW051',12.,2.8,'SAM'),
 'TC2':('TW052',8.7,2.6,'TWaa'),
 'FMTV':('US149',7.206,2.44,'US149'),'PLS':('US151',10.795,2.44,'US151')}
AIR={
 'P3':('TW067',35.6,30.4,'P3'),'EA37':('US168',29.4,28.5,'G550'),
 'IDF':('TW064',14.2,9.46,'IDF'),'PUMA':('US179',1.4,2.8,'PUMA'),
 'CARD':('TW068',1.4,2.1,'TW068'),'ALBA':('TW069',8.7,10.5,'TW069'),
 'SB3':('US183',.52, .69,'SB'),'SB6':('US184',1.3,1.57,'SB')}
# Store name, stylised length, body radius, fin span radius, photo key
PODS={
 'AMRA':('AIM-120',3.66,.089,.27,'ST120'),'WIND':('AIM-9',3.02,.065,.31,'ST9'),
 'HARM':('AGM-88',4.17,.13,.56,'ST88'),'MAV':('AGM-65',2.49,.153,.36,'ST65'),
 'HAR':('AGM-84',3.84,.173,.46,'ST84'),'JASS':('AGM-158',4.27,.242,.4,'ST158'),
 'HELL':('AGM-114',1.63,.089,.17,'ST114'),'LGB':('GBU-12',3.33,.142,.37,'ST12'),
 'JDAM':('GBU-32',3.05,.184,.32,'ST32'),'SDB':('GBU-39',1.8,.095,.145,'ST39'),
 'MK82':('Mk 82',2.21,.137,.22,'ST82'),'MAGIC':('Magic',2.75,.078,.32,'STMA'),
 'MICA':('MICA',3.1,.08,.23,'STMI'),'TCONE':('TC-1',2.87,.064,.32,'STTC'),
 'TCTWO':('TC-2',3.6,.095,.31,'TWaa'),'JAM':('ALQ-99',3.9,.215,.32,'STK')}
EXTRA={k:v[0] for k,v in {**NAVY,**ARMOR,**AIR}.items()}
STORE_KEYS=['BU'+k for k in PODS]
