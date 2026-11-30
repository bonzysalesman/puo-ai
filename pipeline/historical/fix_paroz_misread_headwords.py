"""Correct Paroz (1946) headwords and glosses that the OCR misread, keeping their POS.

Found by comparing Paroz with Jacottet and read on the page images
(historical/paroz/images):

    page 240   ana (anne) v.i., to swear              OCR gloss "to sweat"
    page 245   hōla (hōtse or hōlile) v.i., to grow   OCR "héla", the spelling of héla "to mow"
    page 247   kŏala (kŏetsē) v.t., to shut           OCR "Roala"
    page 262   tšōha (tšōhile) v.i., to get frightened  OCR "tsoha", Jacottet's "to rise"

The rest come from re-running the OCR on every page (tesseract eng+fra, 2x),
lining each headword up with its line, and reading on the image each of the
357 headwords whose letters differed. 277 were misread: the OCR turns the
marked o of Paroz into é, 6, d or ô (bahélé for bahōlō), k into R, e into € or &,
lĕ into Jé or dé. They are written with the marks as printed (ō ŏ ò ē ĕ è).
Headwords whose letters were right are left as they are, so some older entries
still write ō and ŏ as ô (qôsa, -tônana, hôla).

Usage:
  python pipeline/historical/fix_paroz_misread_headwords.py [--dry-run]
"""
import argparse
import datetime
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fix_jacottet_headwords import _set_headword  # noqa: E402

# entry_id: (misread headword, headword, gloss or None to keep, image page)
FIX = {
    "st_PAR_008f290b": ("ana", "ana", "to swear", 240),
    "st_PAR_90dc7d83": ('alésa', 'alōsa', None, 240),
    "st_PAR_d7cb0437": ('aréla', 'arōla', None, 240),
    "st_PAR_ed0b87cb": ('bahélé', 'bahōlō', None, 240),
    "st_PAR_6391190f": ('bajéa', 'bajŏa', None, 240),
    "st_PAR_fec5106e": ('babebé', 'bōbèbè', None, 241),
    "st_PAR_7dab966d": ('bdéa', 'bōĕa', None, 241),
    "st_PAR_f93d6526": ('ôdéa', 'bòĕa', None, 241),
    "st_PAR_97f30a8d": ('bééla', 'bōela', None, 241),
    "st_PAR_b490c40c": ('béhlanya', 'bōhlanya', None, 241),
    "st_PAR_4a265ed4": ('béhlokôa', 'bōhlòkŏa', None, 241),
    "st_PAR_fe686047": ('bohIRG', 'bōhlōkō', None, 241),
    "st_PAR_2653e5aa": ('bohdbé', 'bōhòbè', None, 241),
    "st_PAR_c0b8a415": ('baikétld', 'bōikètlò', None, 241),
    "st_PAR_345a6e81": ('béima', 'bōima', None, 241),
    "st_PAR_de86f605": ('béitsépd', 'bōitšèpò', None, 241),
    "st_PAR_4e34b521": ('bélaéa', 'bōlaĕa', None, 241),
    "st_PAR_fc584afe": ('balla', 'bolla', None, 241),
    "st_PAR_4f6f3a57": ('béléka', 'bōlōka', None, 241),
    "st_PAR_d1716320": ('honahala', 'bònahala', None, 241),
    "st_PAR_367fd36d": ('béngata', 'bōngata', None, 241),
    "st_PAR_cde0163c": ('béndlo', 'bōnòlò', None, 241),
    "st_PAR_9c321ab8": ('bdomô', 'bōomō', None, 242),
    "st_PAR_b1481c0c": ('béphéld', 'bōphēlò', None, 242),
    "st_PAR_0ff8f44e": ('béphiriméla', 'bōphirimèla', None, 242),
    "st_PAR_1c3c7c2a": ('bégheku', 'bōqheku', None, 242),
    "st_PAR_0fe57875": ('bôréa', 'bōrŏa', None, 242),
    "st_PAR_ef1c0c4f": ('bérikhde', 'bōrikhŏe', None, 242),
    "st_PAR_af3379ff": ('bdsiu', 'bōsiu', None, 242),
    "st_PAR_bba2c2a1": ('bétsa', 'bōtsa', None, 242),
    "st_PAR_0db99d8e": ('bétséa', 'bōtsŏa', None, 242),
    "st_PAR_3da882aa": ('butséa', 'butsŏa', None, 242),
    "st_PAR_0350a82f": ('é/', 'ē', None, 242),
    "st_PAR_23dbd95f": ('€a', 'ĕa', None, 242),
    "st_PAR_161d83fe": ('tka', 'ĕka', None, 242),
    "st_PAR_6f3d1d41": ('ehetsa', 'eketsa', None, 242),
    "st_PAR_bef22fed": ('€mpa', 'ēmpa', None, 242),
    "st_PAR_f326cc7b": ('é€no', 'ēng', None, 242),
    "st_PAR_655bc5c3": ('erekist', 'erekisi', None, 242),
    "st_PAR_43e77cf8": ('€tsde', 'ētsŏe', None, 243),
    "st_PAR_c672185d": ('fokdla', 'fŏkòla', None, 243),
    "st_PAR_b42449e3": ('Ffokotsa', 'fokotsa', None, 243),
    "st_PAR_6a55ea12": ('fothéla', 'fōthōla', None, 243),
    "st_PAR_3b8f1031": ('habéndle', 'habōnòlò', None, 243),
    "st_PAR_f9017d5d": ('hahlané', 'hahlanō', None, 243),
    "st_PAR_2c4a2ac2": ('hakhutgSanyané', 'hakhutšŏanyanē', None, 243),
    "st_PAR_5c7d46e0": ('hammdhé', 'hammòhò', None, 244),
    "st_PAR_93a216b3": ('haménate', 'hamōnate', None, 244),
    "st_PAR_ed13aa0e": ('hanitlé', 'hantlè', None, 244),
    "st_PAR_e6c38229": ('hlakéla', 'hlakōla', None, 244),
    "st_PAR_dad8338e": ('hladéla', 'hlaōla', None, 244),
    "st_PAR_36334d44": ('hlatséa', 'hlatsŏa', None, 244),
    "st_PAR_e0b65a96": ('hlda', 'hlŏa', None, 244),
    "st_PAR_bf4eead9": ('hldéa', 'hlŏĕa', None, 244),
    "st_PAR_f816d091": ('hldhonolofala', 'hlòhònòlòfala', None, 244),
    "st_PAR_8f36b6eb": ('hlekahala', 'hlòkahala', None, 244),
    "st_PAR_73801855": ("héla", "hôla", None, 245),
    "st_PAR_7aa056b1": ('hloléhéléa', 'hlōlōhèlŏa', None, 245),
    "st_PAR_8ab3de35": ('hldoho', 'hlòòhò', None, 245),
    "st_PAR_d3547052": ('hlépha', 'hlōpha', None, 245),
    "st_PAR_12efbbb8": ('héeba', 'hŏèba', None, 245),
    "st_PAR_dc23e7b6": ('héeletsa', 'hōeletsa', None, 245),
    "st_PAR_35fe24bb": ('hélimé', 'hōlimō', None, 245),
    "st_PAR_ffd51263": ('hélimo', 'hōlimō hō', None, 245),
    "st_PAR_b2daa786": ('hélô', '-hōlō', None, 245),
    "st_PAR_c63c0513": ('hdpéla', 'hōpōla', None, 245),
    "st_PAR_206c468a": ('hépétsa', 'hōpōtsa', None, 245),
    "st_PAR_c7809081": ('hésasa', 'hōsasa', None, 245),
    "st_PAR_27c9062c": ('tsa', 'isa', None, 245),
    "st_PAR_d852c2ed": ('tsad', 'isaō', None, 245),
    "st_PAR_a603bfad": ('hléla', 'hlōla', None, 245),
    "st_PAR_3f9774e4": ('hé', 'hō', None, 245),
    "st_PAR_4724775b": ('kajend', 'kajenō', None, 246),
    "st_PAR_9e956d6d": ('kamoé', 'kamoō', None, 246),
    "st_PAR_178b4c9a": ('kaéfela', 'kaōfèla', None, 246),
    "st_PAR_498de567": ('karabé', 'karabò', None, 246),
    "st_PAR_328f2d0e": ('Rarôlo', 'karōlò', None, 246),
    "st_PAR_87cb1163": ('Rata', 'kata', None, 246),
    "st_PAR_2f9eb731": ('Reletsô', 'keletsō', None, 246),
    "st_PAR_48a0280a": ('Rélélid', 'kèlèllò', None, 246),
    "st_PAR_3018ab32": ('Rha', 'kha', None, 246),
    "st_PAR_32397755": ('Rhabané', 'khabanē', None, 246),
    "st_PAR_5da58301": ('Rhahla', 'khahla', None, 246),
    "st_PAR_84a38409": ("Roala", "kôala", None, 247),
    "st_PAR_93b428f9": ('khadla', 'khaōla', None, 247),
    "st_PAR_4d07fd26": ('Rhaéld', 'khaōlò', None, 247),
    "st_PAR_18050f23": ('Rhaphatséha', 'khaphatsèha', None, 247),
    "st_PAR_1461912f": ('khathélla', 'khathōlla', None, 247),
    "st_PAR_40714c6a": ('Rhétha', 'khètha', None, 247),
    "st_PAR_01587939": ('R&héelé', 'khŏèlè', None, 247),
    "st_PAR_12528354": ('&héeli', 'khŏeli', None, 247),
    "st_PAR_709666b5": ('Rholisa', 'kholisa', None, 247),
    "st_PAR_8951780d": ('Rhold', 'khòlò', None, 247),
    "st_PAR_9170f602": ('Rhdloa', 'khòlŏa', None, 247),
    "st_PAR_64858762": ('Rhémaréla', 'khōmarèla', None, 247),
    "st_PAR_953372d3": ('Rkhomé', 'khomō', None, 247),
    "st_PAR_4538abf4": ('Rhopisa', 'khōpisa', None, 247),
    "st_PAR_351cab4c": ('Rhora', 'khōra', None, 247),
    "st_PAR_6e1a8424": ('Rhoroha', 'khōrōha', None, 247),
    "st_PAR_1910c174": ('Rhothala', 'khōthala', None, 247),
    "st_PAR_426ded50": ('Rhothatsa', 'khōthatsa', None, 247),
    "st_PAR_01e8c46d": ('Rhotsd', 'khòtsò', None, 247),
    "st_PAR_b5d7e71e": ('Rhumama', 'khumama', None, 247),
    "st_PAR_279c2118": ('Rhutla', 'khutla', None, 247),
    "st_PAR_128a3ad6": ('&hutsana', 'khutsana', None, 247),
    "st_PAR_13590d0e": ('khutanyané', '-khutšŏanyanē', None, 247),
    "st_PAR_7c3eb175": ('Réahéla', 'kŏahèla', None, 247),
    "st_PAR_27ce92d9": ('Rana', 'kŏana', None, 247),
    "st_PAR_94d07dd7": ('kOand', 'kŏanō', None, 247),
    "st_PAR_903c0c8c": ('RObé', 'kōbò', None, 247),
    "st_PAR_f9adc530": ('kéléba', 'kòlòba', None, 247),
    "st_PAR_d53d9f10": ('Rélabe', 'kōlōbè', None, 247),
    "st_PAR_d6a5fb4e": ('képa', 'kōpa', None, 248),
    "st_PAR_4d688d0f": ('Rotula', 'kotula', None, 248),
    "st_PAR_d9333c00": ('léétd', 'lĕètò', None, 248),
    "st_PAR_060ba5cb": ('léfats', 'lĕfatšē', None, 248),
    "st_PAR_ca3b3700": ('l&fika', 'lĕfika', None, 248),
    "st_PAR_1b99182f": ('latéla', 'latōla', None, 248),
    "st_PAR_5ba20f49": ('l&hlaka', 'lĕhlaka', None, 249),
    "st_PAR_5777112d": ('léhlaséit', 'lĕhlasēli', None, 249),
    "st_PAR_b304e575": ('l&hléa', 'lĕhlŏa', None, 249),
    "st_PAR_0ced34e8": ('l&hldhondld', 'lĕhlòhònòlò', None, 249),
    "st_PAR_2f52e75a": ('lthélimé', 'lĕhōlimō', None, 249),
    "st_PAR_268d0073": ('l&ind', 'lĕinò', None, 249),
    "st_PAR_4a583b06": ('léjéé', 'lĕjŏè', None, 249),
    "st_PAR_79c88cf5": ('l&ka', 'lĕka', None, 249),
    "st_PAR_fda1b3db": ('lékhétld', 'lĕkhètlò', None, 249),
    "st_PAR_317373f1": ('lékhdlôé', 'lĕkhōlō', None, 249),
    "st_PAR_401e1292": ('Lékhééa', 'Lĕkhŏa', None, 249),
    "st_PAR_5747670e": ('lékhuld', 'lĕkhulò', None, 249),
    "st_PAR_4274a238": ('lékéala', 'lĕkŏala', None, 249),
    "st_PAR_d1df1d16": ('lélibdhd', 'lĕlibòhò', None, 249),
    "st_PAR_8bc6995a": ('léldéala', 'lĕlŏala', None, 249),
    "st_PAR_aac5e583": ('leméha', 'lemōha', None, 249),
    "st_PAR_a07d5fdd": ('léngélé', 'lĕngòlè', None, 249),
    "st_PAR_2f6a4fc4": ('léngold', 'lĕngòlò', None, 249),
    "st_PAR_e68e0b68": ('léntsd?', 'lĕntsŏē', None, 250),
    "st_PAR_d4671bde": ('léôtéô', 'lĕōtō', None, 250),
    "st_PAR_4f4184ab": ('léqgdsa', 'lĕqōsa', None, 250),
    "st_PAR_bfacd9bd": ('lérapoé', 'lĕrapò', None, 250),
    "st_PAR_985793b9": ('Jéséla', 'lĕsēla', None, 250),
    "st_PAR_d93e4436": ('léshdmé', 'lĕshōmè', None, 250),
    "st_PAR_3d752d67": ('léséba', 'lĕsōba', None, 250),
    "st_PAR_cafb94c6": ('lésdlé', 'lĕsòlè', None, 250),
    "st_PAR_19cceb0a": ('létahéa', 'lĕtahŏa', None, 250),
    "st_PAR_d6c584fe": ('Jéthd', 'lĕthò', None, 250),
    "st_PAR_be336d1d": ('déting', 'lĕting', None, 250),
    "st_PAR_84309337": ('détlotld', 'lĕtlòtlò', None, 250),
    "st_PAR_79d53500": ('déténa', 'lĕtōna', None, 250),
    "st_PAR_be5c1d8e": ('léifoé.¢', 'lētšŏelē', None, 251),
    "st_PAR_2f8746fb": ('létsdhé', 'lĕtsòhò', None, 251),
    "st_PAR_b473ad9b": ('létsépa', 'lĕtsōpa', None, 251),
    "st_PAR_c5431bcc": ('léana', 'lŏana', None, 251),
    "st_PAR_a9f65563": ('ldantsa', 'lŏantša', None, 251),
    "st_PAR_84831718": ('lôkélla', 'lōkōlla', None, 251),
    "st_PAR_84063b3c": ('mafolé-fôlô', 'mafōlō-fōlō', None, 251),
    "st_PAR_e18f0667": ('maléti', 'malōti', None, 251),
    "st_PAR_cdf090c2": ('mantsibééa', 'mantsibōĕa', None, 251),
    "st_PAR_a0693012": ('maséabi', 'masŏabi', None, 251),
    "st_PAR_66759a0c": ('léma', 'lōma', None, 251),
    "st_PAR_d6d4fdbd": ('>méthé', "'mēthē", None, 252),
    "st_PAR_40cd39e0": ('méahléli', 'mŏahlōli', None, 252),
    "st_PAR_b118ed0a": ('méett', 'mōeti', None, 252),
    "st_PAR_222fe3cc": ('moferé-feéré', 'mōfērē-fērē', None, 252),
    "st_PAR_a555c3fc": ('méhau', 'mōhau', None, 252),
    "st_PAR_27a4af37": ('méhlanka', 'mōhlanka', None, 252),
    "st_PAR_ff227793": ('mohloméng', 'mōhlomōng', None, 252),
    "st_PAR_cffb2c40": ('mohéli', 'mōhōli', None, 252),
    "st_PAR_cf5caab9": ('mohéma', 'mōhōma', None, 252),
    "st_PAR_02fab85d": ('moRhôa', 'mōkhŏa', None, 252),
    "st_PAR_da32da05": ('mokhéenyana', 'mōkhŏenyana', None, 252),
    "st_PAR_1da48969": ('mékhosi', 'mōkhosi', None, 252),
    "st_PAR_e7ee0a64": ('_mOkôkô', 'mōkōkō', None, 252),
    "st_PAR_b9e4edce": ('mORotla', 'mōkotla', None, 252),
    "st_PAR_56b537be": ('modlad', 'mōlaò', None, 252),
    "st_PAR_540a0718": ('méléko', 'mōlēkò', None, 252),
    "st_PAR_ddebef2d": ('mélémo', 'mōlēmò', None, 252),
    "st_PAR_d5c18e59": ('moliké', 'mōlikò', None, 253),
    "st_PAR_d8b31c9f": ('Mélimé', 'Mōlimō', None, 253),
    "st_PAR_71347b67": ('mollé', 'mōllò', None, 253),
    "st_PAR_01613eb8": ('moélot', 'mōloi', None, 253),
    "st_PAR_0d45b199": ('mélomé', 'mōlomō', None, 253),
    "st_PAR_1f4ad953": ('mélumo', 'mōlumò', None, 253),
    "st_PAR_5abd85f8": ('méluéané', 'mōluŏanē', None, 253),
    "st_PAR_34cedf0e": ('emdéngala', 'mōngala', None, 253),
    "st_PAR_369459a0": ('mônna-modhalô', 'mōnna-mōhōlō', None, 253),
    "st_PAR_ee42a17b": ('mond', 'monō', None, 253),
    "st_PAR_aff8b299": ('monéana', 'mōnŏana', None, 253),
    "st_PAR_ae79b398": ('mondéngoaha', 'monōngŏaha', None, 253),
    "st_PAR_cc558a7e": ('méonyako', 'mōnyakò', None, 253),
    "st_PAR_03d1e81f": ('méputso', 'mōputsò', None, 253),
    "st_PAR_55edce35": ('morad', 'mōraō', None, 253),
    "st_PAR_c04461a9": ('méréna', 'mōrèna', None, 253),
    "st_PAR_b759a72d": ('méréro', 'mōrèrò', None, 253),
    "st_PAR_6b89059f": ('Méréa', 'Mōrŏa', None, 253),
    "st_PAR_181c0d90": ('endsali', 'mōsali', None, 253),
    "st_PAR_98d449bd": ('mosali-mohdlé', 'mōsali-mōhōlō', None, 253),
    "st_PAR_bc8b514d": ('moésebetsi', 'mōsebetsi', None, 253),
    "st_PAR_1fecca9a": ('méashémané', 'mōshēmanē', None, 253),
    "st_PAR_516f13cd": ('Moséthé', 'Mōsōthō', None, 254),
    "st_PAR_1ca319b0": ('méthé', 'mōthō', None, 254),
    "st_PAR_5ff02433": ('métohd', 'mōtòhò', None, 254),
    "st_PAR_83e59c38": ('métsô', 'mōtsō', None, 254),
    "st_PAR_deb64685": ('motsdala', 'mōtsŏala', None, 254),
    "st_PAR_9134bdc5": ('ngéana', 'ngŏana', None, 254),
    "st_PAR_6b771d9c": ('ngéanana', 'ngŏanana', None, 254),
    "st_PAR_2aa47a6b": ('ngéan’eso', "ngŏan'eso", None, 254),
    "st_PAR_8e9fe43d": ('ngoôé', '-ngŏē', None, 254),
    "st_PAR_4fb8289d": ('nkée', 'nkŏè', None, 255),
    "st_PAR_1e906a9e": ('nots', "'notši", None, 255),
    "st_PAR_ae6a53a2": ('ntate-mdhôld', 'ntate-mōhōlō', None, 255),
    "st_PAR_b5ec4872": ('nthd', 'nthò', None, 255),
    "st_PAR_0c3ff5fc": ('ntld', 'ntlō', None, 255),
    "st_PAR_16e32691": ('ntfa', 'ntša', None, 255),
    "st_PAR_6c12b171": ('nyéôeé', 'nyèŏè', None, 255),
    "st_PAR_3717272d": ('nydloha', 'nyōlōha', None, 255),
    "st_PAR_33ef71a7": ('nydlosa', 'nyōlōsa', None, 255),
    "st_PAR_cb0dd8f5": ('nyoroéa', 'nyòrŏa', None, 255),
    "st_PAR_6914e74e": ('oréha', 'orōha', None, 255),
    "st_PAR_1e61b054": ('dtla', 'òtla', None, 255),
    "st_PAR_35394725": ('otlélla', 'otlōlla', None, 255),
    "st_PAR_77b99d9a": ('dtséla', 'òtsèla', None, 255),
    "st_PAR_b837011e": ('néa', 'nŏa', None, 255),
    "st_PAR_e47e4f21": ('pald', 'palò', None, 256),
    "st_PAR_a313961b": ('phekéla', 'phekōla', None, 256),
    "st_PAR_de42907d": ('phafé', 'phōfō', None, 256),
    "st_PAR_95cd6a50": ('phokajee', 'phōkōjŏè', None, 256),
    "st_PAR_53a77bc4": ('pholé', 'phōlō', None, 256),
    "st_PAR_818cd060": ('phélosa', 'phōlōsa', None, 256),
    "st_PAR_3d927470": ('phoofold', 'phòòfòlò', None, 256),
    "st_PAR_fc3b67e2": ('pitsd', 'pitsò', None, 256),
    "st_PAR_b59ae250": ('pohe', 'pòhò', None, 256),
    "st_PAR_1d673ee3": ('polalé', 'pōlèlò', None, 256),
    "st_PAR_1c3c1c21": ('peta', 'pòta', None, 256),
    "st_PAR_066f37c2": ('potsd', 'pōtsò', None, 257),
    "st_PAR_0f7c727e": ('butsa', 'putsa', None, 257),
    "st_PAR_2fb32d5a": ('qalé', 'qalò', None, 257),
    "st_PAR_5324b034": ('gqamaka', 'qamaka', None, 257),
    "st_PAR_2baf5882": ('qgéta', 'qèta', None, 257),
    "st_PAR_b210479e": ('qgétélld', 'qètèllò', None, 257),
    "st_PAR_89dc68d8": ('qhaqhdlla', 'qhaqhōlla', None, 257),
    "st_PAR_f3d61a5c": ('réala', 'rōala', None, 257),
    "st_PAR_8f3dd6b4": ('rdobala', 'ròbala', None, 257),
    "st_PAR_4a91bfc9": ('rdka', 'rōka', None, 258),
    "st_PAR_9b5763bd": ('rurt', 'ruri', None, 258),
    "st_PAR_7120f1c7": ('$a', 'sa', None, 258),
    "st_PAR_32e349c2": ('santhaé, in', 'santhaō', None, 258),
    "st_PAR_ff4a0a28": ('séhla,adj', '-sèhla', None, 258),
    "st_PAR_0e0878ec": ('sthlaha', 'sēhlaha', None, 258),
    "st_PAR_8638bd98": ('sthlopha', 'sēhlòpha', None, 258),
    "st_PAR_85175f7b": ('stikokotlélo', 'sēikòkòtlèlò', None, 258),
    "st_PAR_8accf159": ('stkolo', 'sēkolo', None, 258),
    "st_PAR_c0615f35": ('séndtlolo', 'sēnòtlòlò', None, 258),
    "st_PAR_68cf4f0a": ('sényéeha', 'sēnyèha', None, 258),
    "st_PAR_596a7a61": ('sétloholé', 'sētlōhōlō', None, 259),
    "st_PAR_aa41f5a8": ('shéa', 'shŏa', None, 259),
    "st_PAR_f6e87c13": ('si€a', 'siĕa', None, 259),
    "st_PAR_35fe51f7": ('sitda', 'sitŏa', None, 259),
    "st_PAR_619828c9": ('sOaba', 'sŏaba', None, 259),
    "st_PAR_36f1d1e7": ('tabéha', 'tabōha', None, 259),
    "st_PAR_8a3bc5a7": ('tabéla', 'tabōla', None, 259),
    "st_PAR_8a51f652": ('thabd', 'thabò', None, 260),
    "st_PAR_d2e735e2": ('thapé', 'thapò', None, 260),
    "st_PAR_79ab2c32": ('thusé', 'thusò', None, 260),
    "st_PAR_c5f0530c": ('ti€a', 'tiĕa', None, 260),
    "st_PAR_e07189ed": ('tléla', 'tlōla', None, 261),
    "st_PAR_bb6cf5a7": ('tlésa', 'tlōsa', None, 261),
    "st_PAR_f77ea0d0": ('tékelo', 'tōkèlò', None, 261),
    "st_PAR_5c042db5": ('tsébd', 'tsēbò', None, 261),
    "st_PAR_c5ea2904": ('t#éha', 'tšèha', None, 261),
    "st_PAR_9dd5e9ed": ('téthals', '-tšēhali', None, 261),
    "st_PAR_7f9fa448": ('téhetsa', 'tšēhetsa', None, 261),
    "st_PAR_29ba3952": ('t&la', 'tšēla', None, 261),
    "st_PAR_5904bdcd": ('tfélisa', 'tšēlisa', None, 261),
    "st_PAR_7a759427": ('téépd', 'tšèpò', None, 261),
    "st_PAR_b57a32f8": ('tšdaéa', 'tšŏaĕa', None, 261),
    "st_PAR_29e5348c": ('t§Sanéla', 'tšŏanèla', None, 261),
    "st_PAR_c953729b": ('tfdara', 'tšŏara', None, 261),
    "st_PAR_1e431485": ("tsoha", "tšôha", None, 262),
    "st_PAR_986d2e79": ('tsdha', 'tsōha', None, 262),
    "st_PAR_8788409d": ('utléahala', 'utlŏahala', None, 262),
}
SOURCE = "Paroz 1946, re-read from the page image, p.{}"


def apply(lexicon):
    """Correct headwords in place. Return [(entry_id, old, new)]; [] when already done."""
    changes = []
    for e in lexicon:
        spec = FIX.get(e["entry_id"])
        if spec is None:
            continue
        _misread, headword, gloss, page = spec
        old = e["headword_sesotho"][0]["orthographic"]
        s = next(s for s in e["senses"] if s["sense_id"].startswith(e["entry_id"]))
        if old == headword and (gloss is None or s["definition_en"] == gloss):
            continue
        if old != headword:
            _set_headword(e, headword)
            e["morphology"]["root"] = headword
        if gloss is not None:
            s["definition_en"] = gloss
        s["gloss_source"] = SOURCE.format(page)
        changes.append((e["entry_id"], old, headword))
    return changes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    lexicon = json.load(open(args.lexicon, encoding="utf-8"))
    changes = apply(lexicon)
    print(f"Corrected {len(changes)} Paroz entries:")
    for eid, old, new in changes:
        print(f"  {eid}: {old} -> {new}")
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(args.lexicon, bdir)
    with open(args.lexicon, "w", encoding="utf-8") as f:
        json.dump(lexicon, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"Backed up to {bdir}; wrote {args.lexicon}.")


if __name__ == "__main__":
    main()
