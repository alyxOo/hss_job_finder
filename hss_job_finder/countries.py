"""Land einer Stelle als deutscher Ländername, für Anzeige und Filter im Bericht.

Die Quellen schreiben das Land sehr unterschiedlich: "Spain", "Mexiko",
"Dubai, DU, United Arab Emirates", "DEUTSCHLAND", "Taipeh" oder gar nicht
(Arbeitsagentur: nur der Ort). Die Tabelle unten stammt aus ISO 3166-1
(englische Namen, Alpha-3-Kürzel, deutsche Übersetzung), ergänzt um
gängige Schreibweisen aus den Quellen.
"""
from __future__ import annotations

import re
import unicodedata

from .model import Job

COUNTRIES: list[tuple[str, str, tuple[str, ...]]] = [
    ('AF', 'Afghanistan', ('AFG', 'Afghanistan', 'Islamic Republic of Afghanistan')),
    ('AL', 'Albanien', ('ALB', 'Albania', 'Albanien', 'Republic of Albania')),
    ('DZ', 'Algerien', ('Algeria', 'Algerien', 'DZA', "People's Democratic Republic of Algeria")),
    ('AS', 'Amerikanisch-Samoa', ('ASM', 'American Samoa', 'Amerikanisch-Samoa')),
    ('VI', 'Amerikanische Jungferninseln', ('Amerikanische Jungferninseln', 'VIR', 'Virgin Islands of the United States', 'Virgin Islands, U.S.')),
    ('AD', 'Andorra', ('AND', 'Andorra', 'Principality of Andorra')),
    ('AO', 'Angola', ('AGO', 'Angola', 'Republic of Angola')),
    ('AI', 'Anguilla', ('AIA', 'Anguilla')),
    ('AQ', 'Antarktis', ('ATA', 'Antarctica', 'Antarktis')),
    ('AG', 'Antigua und Barbuda', ('ATG', 'Antigua and Barbuda', 'Antigua und Barbuda')),
    ('AR', 'Argentinien', ('ARG', 'Argentina', 'Argentine Republic', 'Argentinien')),
    ('AM', 'Armenien', ('ARM', 'Armenia', 'Armenien', 'Republic of Armenia')),
    ('AW', 'Aruba', ('ABW', 'Aruba')),
    ('AZ', 'Aserbaidschan', ('AZE', 'Aserbaidschan', 'Azerbaijan', 'Republic of Azerbaijan')),
    ('AU', 'Australien', ('AUS', 'Australia', 'Australien')),
    ('BS', 'Bahamas', ('BHS', 'Bahamas', 'Commonwealth of the Bahamas')),
    ('BH', 'Bahrain', ('BHR', 'Bahrain', 'Kingdom of Bahrain')),
    ('BD', 'Bangladesch', ('BGD', 'Bangladesch', 'Bangladesh', "People's Republic of Bangladesh")),
    ('BB', 'Barbados', ('BRB', 'Barbados')),
    ('BY', 'Belarus', ('BLR', 'Belarus', 'Republic of Belarus')),
    ('BE', 'Belgien', ('BEL', 'Belgien', 'Belgium', 'Kingdom of Belgium')),
    ('BZ', 'Belize', ('BLZ', 'Belize')),
    ('BJ', 'Benin', ('BEN', 'Benin', 'Republic of Benin')),
    ('BM', 'Bermuda', ('BMU', 'Bermuda')),
    ('BT', 'Bhutan', ('BTN', 'Bhutan', 'Kingdom of Bhutan')),
    ('BO', 'Bolivien', ('BOL', 'Bolivia', 'Bolivia, Plurinational State of', 'Bolivien', 'Bolivien, Plurinationaler Staat', 'Plurinational State of Bolivia')),
    ('BQ', 'Bonaire, Sint Eustatius und Saba', ('BES', 'Bonaire, Sint Eustatius and Saba', 'Bonaire, Sint Eustatius und Saba')),
    ('BA', 'Bosnien und Herzegowina', ('BIH', 'Bosnia and Herzegovina', 'Bosnien und Herzegowina', 'Bosnien-Herzegowina', 'Bosnia-Herzegovina', 'Bosnien', 'Bosnia', 'Republic of Bosnia and Herzegovina')),
    ('BW', 'Botsuana', ('BWA', 'Botsuana', 'Botswana', 'Republic of Botswana')),
    ('BV', 'Bouvet-Insel', ('BVT', 'Bouvet Island', 'Bouvet-Insel')),
    ('BR', 'Brasilien', ('BRA', 'Brasilien', 'Brazil', 'Federative Republic of Brazil')),
    ('VG', 'Britische Jungferninseln', ('Britische Jungferninseln', 'British Virgin Islands', 'VGB', 'Virgin Islands, British')),
    ('IO', 'Britisches Territorium im Indischen Ozean', ('Britisches Territorium im Indischen Ozean', 'British Indian Ocean Territory', 'IOT')),
    ('BN', 'Brunei', ('BRN', 'Brunei', 'Brunei Darussalam')),
    ('BG', 'Bulgarien', ('BGR', 'Bulgaria', 'Bulgarien', 'Republic of Bulgaria')),
    ('BF', 'Burkina Faso', ('BFA', 'Burkina Faso')),
    ('BI', 'Burundi', ('BDI', 'Burundi', 'Republic of Burundi')),
    ('KY', 'Cayman-Inseln', ('CYM', 'Cayman Islands', 'Cayman-Inseln')),
    ('CL', 'Chile', ('CHL', 'Chile', 'Republic of Chile')),
    ('CN', 'China', ('CHN', 'China', "People's Republic of China")),
    ('CK', 'Cookinseln', ('COK', 'Cook Islands', 'Cookinseln')),
    ('CR', 'Costa Rica', ('CRI', 'Costa Rica', 'Republic of Costa Rica')),
    ('CW', 'Curaçao', ('CUW', 'Curaçao')),
    ('CI', "Côte d'Ivoire", ('CIV', "Côte d'Ivoire", "Republic of Côte d'Ivoire")),
    ('CD', 'Demokratische Republik Kongo', ('COD', 'Congo, The Democratic Republic of the', 'Demokratische Republik Kongo')),
    ('DE', 'Deutschland', ('DEU', 'Deutschland', 'Federal Republic of Germany', 'Germany')),
    ('DM', 'Dominica', ('Commonwealth of Dominica', 'DMA', 'Dominica')),
    ('DO', 'Dominikanische Republik', ('DOM', 'Dominican Republic', 'Dominikanische Republik')),
    ('DJ', 'Dschibuti', ('DJI', 'Djibouti', 'Dschibuti', 'Republic of Djibouti')),
    ('DK', 'Dänemark', ('DNK', 'Denmark', 'Dänemark', 'Kingdom of Denmark')),
    ('EC', 'Ecuador', ('ECU', 'Ecuador', 'Republic of Ecuador')),
    ('SV', 'El Salvador', ('El Salvador', 'Republic of El Salvador', 'SLV')),
    ('ER', 'Eritrea', ('ERI', 'Eritrea', 'the State of Eritrea')),
    ('EE', 'Estland', ('EST', 'Estland', 'Estonia', 'Republic of Estonia')),
    ('SZ', 'Eswatini', ('Eswatini', 'Kingdom of Eswatini', 'SWZ')),
    ('FK', 'Falklandinseln (Malwinen)', ('FLK', 'Falkland Islands (Malvinas)', 'Falklandinseln (Malwinen)')),
    ('FJ', 'Fidschi', ('FJI', 'Fidschi', 'Fiji', 'Republic of Fiji')),
    ('FI', 'Finnland', ('FIN', 'Finland', 'Finnland', 'Republic of Finland')),
    ('FR', 'Frankreich', ('FRA', 'France', 'Frankreich', 'French Republic')),
    ('GF', 'Französisch-Guyana', ('Französisch-Guyana', 'French Guiana', 'GUF')),
    ('PF', 'Französisch-Polynesien', ('Französisch-Polynesien', 'French Polynesia', 'PYF')),
    ('TF', 'Französische Süd- und Antarktisgebiete', ('ATF', 'Französische Süd- und Antarktisgebiete', 'French Southern Territories')),
    ('FO', 'Färöer-Inseln', ('FRO', 'Faroe Islands', 'Färöer-Inseln')),
    ('GA', 'Gabun', ('GAB', 'Gabon', 'Gabonese Republic', 'Gabun')),
    ('GM', 'Gambia', ('GMB', 'Gambia', 'Republic of the Gambia')),
    ('GE', 'Georgien', ('GEO', 'Georgia', 'Georgien')),
    ('GH', 'Ghana', ('GHA', 'Ghana', 'Republic of Ghana')),
    ('GI', 'Gibraltar', ('GIB', 'Gibraltar')),
    ('GD', 'Grenada', ('GRD', 'Grenada')),
    ('GR', 'Griechenland', ('GRC', 'Greece', 'Griechenland', 'Hellenic Republic')),
    ('GB', 'Großbritannien', ('GBR', 'Großbritannien', 'United Kingdom', 'United Kingdom of Great Britain and Northern Ireland', 'Vereinigtes Königreich')),
    ('GL', 'Grönland', ('GRL', 'Greenland', 'Grönland')),
    ('GP', 'Guadeloupe', ('GLP', 'Guadeloupe')),
    ('GU', 'Guam', ('GUM', 'Guam')),
    ('GT', 'Guatemala', ('GTM', 'Guatemala', 'Republic of Guatemala')),
    ('GG', 'Guernsey', ('GGY', 'Guernsey')),
    ('GN', 'Guinea', ('GIN', 'Guinea', 'Republic of Guinea')),
    ('GW', 'Guinea-Bissau', ('GNB', 'Guinea-Bissau', 'Republic of Guinea-Bissau')),
    ('GY', 'Guyana', ('GUY', 'Guyana', 'Republic of Guyana')),
    ('HT', 'Haiti', ('HTI', 'Haiti', 'Republic of Haiti')),
    ('HM', 'Heard und McDonaldinseln', ('HMD', 'Heard Island and McDonald Islands', 'Heard und McDonaldinseln')),
    ('HN', 'Honduras', ('HND', 'Honduras', 'Republic of Honduras')),
    ('HK', 'Hongkong', ('HKG', 'Hong Kong', 'Hong Kong Special Administrative Region of China', 'Hongkong')),
    ('IN', 'Indien', ('IND', 'India', 'Indien', 'Republic of India')),
    ('ID', 'Indonesien', ('IDN', 'Indonesia', 'Indonesien', 'Republic of Indonesia')),
    ('IM', 'Insel Man', ('IMN', 'Insel Man', 'Isle of Man')),
    ('IQ', 'Irak', ('IRQ', 'Irak', 'Iraq', 'Republic of Iraq')),
    ('IR', 'Iran', ('IRN', 'Iran', 'Iran, Islamic Republic of', 'Iran, Islamische Republik', 'Islamic Republic of Iran')),
    ('IE', 'Irland', ('IRL', 'Ireland', 'Irland')),
    ('IS', 'Island', ('ISL', 'Iceland', 'Island', 'Republic of Iceland')),
    ('IL', 'Israel', ('ISR', 'Israel', 'State of Israel')),
    ('IT', 'Italien', ('ITA', 'Italian Republic', 'Italien', 'Italy')),
    ('JM', 'Jamaika', ('JAM', 'Jamaica', 'Jamaika')),
    ('JP', 'Japan', ('JPN', 'Japan')),
    ('YE', 'Jemen', ('Jemen', 'Republic of Yemen', 'YEM', 'Yemen')),
    ('JE', 'Jersey', ('JEY', 'Jersey')),
    ('JO', 'Jordanien', ('Hashemite Kingdom of Jordan', 'JOR', 'Jordan', 'Jordanien')),
    ('KH', 'Kambodscha', ('Cambodia', 'KHM', 'Kambodscha', 'Kingdom of Cambodia')),
    ('CM', 'Kamerun', ('CMR', 'Cameroon', 'Kamerun', 'Republic of Cameroon')),
    ('CA', 'Kanada', ('CAN', 'Canada', 'Kanada')),
    ('CV', 'Kap Verde', ('CPV', 'Cabo Verde', 'Kap Verde', 'Republic of Cabo Verde')),
    ('KZ', 'Kasachstan', ('KAZ', 'Kasachstan', 'Kazakhstan', 'Republic of Kazakhstan')),
    ('QA', 'Katar', ('Katar', 'QAT', 'Qatar', 'State of Qatar')),
    ('KE', 'Kenia', ('KEN', 'Kenia', 'Kenya', 'Republic of Kenya')),
    ('KG', 'Kirgisistan', ('KGZ', 'Kirgisistan', 'Kyrgyz Republic', 'Kyrgyzstan')),
    ('KI', 'Kiribati', ('KIR', 'Kiribati', 'Republic of Kiribati')),
    ('CC', 'Kokos-(Keeling-)Inseln', ('CCK', 'Cocos (Keeling) Islands', 'Kokos-(Keeling-)Inseln')),
    ('CO', 'Kolumbien', ('COL', 'Colombia', 'Kolumbien', 'Republic of Colombia')),
    ('KM', 'Komoren', ('COM', 'Comoros', 'Komoren', 'Union of the Comoros')),
    ('HR', 'Kroatien', ('Croatia', 'HRV', 'Kroatien', 'Republic of Croatia')),
    ('CU', 'Kuba', ('CUB', 'Cuba', 'Kuba', 'Republic of Cuba')),
    ('KW', 'Kuwait', ('KWT', 'Kuwait', 'State of Kuwait')),
    ('LA', 'Laos', ('LAO', "Lao People's Democratic Republic", 'Laos', 'Laos, Demokratische Volksrepublik')),
    ('LS', 'Lesotho', ('Kingdom of Lesotho', 'LSO', 'Lesotho')),
    ('LV', 'Lettland', ('LVA', 'Latvia', 'Lettland', 'Republic of Latvia')),
    ('LB', 'Libanon', ('LBN', 'Lebanese Republic', 'Lebanon', 'Libanon')),
    ('LR', 'Liberia', ('LBR', 'Liberia', 'Republic of Liberia')),
    ('LY', 'Libyen', ('LBY', 'Libya', 'Libyen')),
    ('LI', 'Liechtenstein', ('LIE', 'Liechtenstein', 'Principality of Liechtenstein')),
    ('LT', 'Litauen', ('LTU', 'Litauen', 'Lithuania', 'Republic of Lithuania')),
    ('LU', 'Luxemburg', ('Grand Duchy of Luxembourg', 'LUX', 'Luxembourg', 'Luxemburg')),
    ('MO', 'Macau', ('MAC', 'Macao', 'Macao Special Administrative Region of China', 'Macau')),
    ('MG', 'Madagaskar', ('MDG', 'Madagascar', 'Madagaskar', 'Republic of Madagascar')),
    ('MW', 'Malawi', ('MWI', 'Malawi', 'Republic of Malawi')),
    ('MY', 'Malaysia', ('MYS', 'Malaysia')),
    ('MV', 'Malediven', ('MDV', 'Maldives', 'Malediven', 'Republic of Maldives')),
    ('ML', 'Mali', ('MLI', 'Mali', 'Republic of Mali')),
    ('MT', 'Malta', ('MLT', 'Malta', 'Republic of Malta')),
    ('MA', 'Marokko', ('Kingdom of Morocco', 'MAR', 'Marokko', 'Morocco')),
    ('MH', 'Marshallinseln', ('MHL', 'Marshall Islands', 'Marshallinseln', 'Republic of the Marshall Islands')),
    ('MQ', 'Martinique', ('MTQ', 'Martinique')),
    ('MR', 'Mauretanien', ('Islamic Republic of Mauritania', 'MRT', 'Mauretanien', 'Mauritania')),
    ('MU', 'Mauritius', ('MUS', 'Mauritius', 'Republic of Mauritius')),
    ('YT', 'Mayotte', ('MYT', 'Mayotte')),
    ('MX', 'Mexiko', ('MEX', 'Mexico', 'Mexiko', 'United Mexican States')),
    ('FM', 'Mikronesien', ('FSM', 'Federated States of Micronesia', 'Micronesia, Federated States of', 'Mikronesien', 'Mikronesien, Föderierte Staaten von')),
    ('MD', 'Moldau', ('MDA', 'Moldau', 'Moldau, Republik', 'Moldova', 'Moldova, Republic of', 'Republic of Moldova')),
    ('MC', 'Monaco', ('MCO', 'Monaco', 'Principality of Monaco')),
    ('MN', 'Mongolei', ('MNG', 'Mongolei', 'Mongolia')),
    ('ME', 'Montenegro', ('MNE', 'Montenegro')),
    ('MS', 'Montserrat', ('MSR', 'Montserrat')),
    ('MZ', 'Mosambik', ('MOZ', 'Mosambik', 'Mozambique', 'Republic of Mozambique')),
    ('MM', 'Myanmar', ('MMR', 'Myanmar', 'Republic of Myanmar')),
    ('NA', 'Namibia', ('NAM', 'Namibia', 'Republic of Namibia')),
    ('NR', 'Nauru', ('NRU', 'Nauru', 'Republic of Nauru')),
    ('NP', 'Nepal', ('Federal Democratic Republic of Nepal', 'NPL', 'Nepal')),
    ('NC', 'Neukaledonien', ('NCL', 'Neukaledonien', 'New Caledonia')),
    ('NZ', 'Neuseeland', ('NZL', 'Neuseeland', 'New Zealand')),
    ('NI', 'Nicaragua', ('NIC', 'Nicaragua', 'Republic of Nicaragua')),
    ('NL', 'Niederlande', ('Kingdom of the Netherlands', 'NLD', 'Netherlands', 'Niederlande')),
    ('NE', 'Niger', ('NER', 'Niger', 'Republic of the Niger')),
    ('NG', 'Nigeria', ('Federal Republic of Nigeria', 'NGA', 'Nigeria')),
    ('NU', 'Niue', ('NIU', 'Niue')),
    ('KP', 'Nordkorea', ("Democratic People's Republic of Korea", "Korea, Democratic People's Republic of", 'Korea, Demokratische Volksrepublik', 'Nordkorea', 'North Korea', 'PRK')),
    ('MK', 'Nordmazedonien', ('MKD', 'Nordmazedonien', 'North Macedonia', 'Republic of North Macedonia')),
    ('NF', 'Norfolkinsel', ('NFK', 'Norfolk Island', 'Norfolkinsel')),
    ('NO', 'Norwegen', ('Kingdom of Norway', 'NOR', 'Norway', 'Norwegen')),
    ('MP', 'Nördliche Marianen', ('Commonwealth of the Northern Mariana Islands', 'MNP', 'Northern Mariana Islands', 'Nördliche Marianen')),
    ('OM', 'Oman', ('OMN', 'Oman', 'Sultanate of Oman')),
    ('PK', 'Pakistan', ('Islamic Republic of Pakistan', 'PAK', 'Pakistan')),
    ('PW', 'Palau', ('PLW', 'Palau', 'Republic of Palau')),
    ('PS', 'Palästinensische Gebiete', ('PSE', 'Palestine, State of', 'Palästina, Staat', 'Palästinensische Gebiete', 'the State of Palestine')),
    ('PA', 'Panama', ('PAN', 'Panama', 'Republic of Panama')),
    ('PG', 'Papua-Neuguinea', ('Independent State of Papua New Guinea', 'PNG', 'Papua New Guinea', 'Papua-Neuguinea')),
    ('PY', 'Paraguay', ('PRY', 'Paraguay', 'Republic of Paraguay')),
    ('PE', 'Peru', ('PER', 'Peru', 'Republic of Peru')),
    ('PH', 'Philippinen', ('PHL', 'Philippinen', 'Philippines', 'Republic of the Philippines')),
    ('PN', 'Pitcairn', ('PCN', 'Pitcairn')),
    ('PL', 'Polen', ('POL', 'Poland', 'Polen', 'Republic of Poland')),
    ('PT', 'Portugal', ('PRT', 'Portugal', 'Portuguese Republic')),
    ('PR', 'Puerto Rico', ('PRI', 'Puerto Rico')),
    ('CG', 'Republik Kongo', ('COG', 'Congo', 'Kongo', 'Republic of the Congo', 'Republik Kongo')),
    ('RW', 'Ruanda', ('RWA', 'Ruanda', 'Rwanda', 'Rwandese Republic')),
    ('RO', 'Rumänien', ('ROU', 'Romania', 'Rumänien')),
    ('RU', 'Russland', ('RUS', 'Russian Federation', 'Russische Föderation', 'Russland')),
    ('RE', 'Réunion', ('REU', 'Réunion')),
    ('MF', 'Saint Martin (Französischer Teil)', ('MAF', 'Saint Martin (Französischer Teil)', 'Saint Martin (French part)')),
    ('BL', 'Saint-Barthélemy', ('BLM', 'Saint Barthélemy', 'Saint-Barthélemy')),
    ('SX', 'Saint-Martin (Niederländischer Teil)', ('SXM', 'Saint-Martin (Niederländischer Teil)', 'Sint Maarten (Dutch part)')),
    ('SB', 'Salomoninseln', ('SLB', 'Salomoninseln', 'Solomon Islands')),
    ('ZM', 'Sambia', ('Republic of Zambia', 'Sambia', 'ZMB', 'Zambia')),
    ('WS', 'Samoa', ('Independent State of Samoa', 'Samoa', 'WSM')),
    ('SM', 'San Marino', ('Republic of San Marino', 'SMR', 'San Marino')),
    ('SA', 'Saudi-Arabien', ('Kingdom of Saudi Arabia', 'SAU', 'Saudi Arabia', 'Saudi-Arabien')),
    ('SE', 'Schweden', ('Kingdom of Sweden', 'SWE', 'Schweden', 'Sweden')),
    ('CH', 'Schweiz', ('CHE', 'Schweiz', 'Swiss Confederation', 'Switzerland')),
    ('SN', 'Senegal', ('Republic of Senegal', 'SEN', 'Senegal')),
    ('RS', 'Serbien', ('Republic of Serbia', 'SRB', 'Serbia', 'Serbien')),
    ('SC', 'Seychellen', ('Republic of Seychelles', 'SYC', 'Seychellen', 'Seychelles')),
    ('SL', 'Sierra Leone', ('Republic of Sierra Leone', 'SLE', 'Sierra Leone')),
    ('ZW', 'Simbabwe', ('Republic of Zimbabwe', 'Simbabwe', 'ZWE', 'Zimbabwe')),
    ('SG', 'Singapur', ('Republic of Singapore', 'SGP', 'Singapore', 'Singapur')),
    ('SK', 'Slowakei', ('SVK', 'Slovak Republic', 'Slovakia', 'Slowakei')),
    ('SI', 'Slowenien', ('Republic of Slovenia', 'SVN', 'Slovenia', 'Slowenien')),
    ('SO', 'Somalia', ('Federal Republic of Somalia', 'SOM', 'Somalia')),
    ('GS', 'South Georgia und die Südlichen Sandwichinseln', ('SGS', 'South Georgia and the South Sandwich Islands', 'South Georgia und die Südlichen Sandwichinseln')),
    ('ES', 'Spanien', ('ESP', 'Kingdom of Spain', 'Spain', 'Spanien')),
    ('LK', 'Sri Lanka', ('Democratic Socialist Republic of Sri Lanka', 'LKA', 'Sri Lanka')),
    ('SH', 'St. Helena, Ascension und Tristan da Cunha', ('SHN', 'Saint Helena, Ascension and Tristan da Cunha', 'St. Helena, Ascension und Tristan da Cunha')),
    ('KN', 'St. Kitts und Nevis', ('KNA', 'Saint Kitts and Nevis', 'St. Kitts und Nevis')),
    ('LC', 'St. Lucia', ('LCA', 'Saint Lucia', 'St. Lucia')),
    ('PM', 'St. Pierre und Miquelon', ('SPM', 'Saint Pierre and Miquelon', 'St. Pierre und Miquelon')),
    ('VC', 'St. Vincent und die Grenadinen', ('Saint Vincent and the Grenadines', 'St. Vincent und die Grenadinen', 'VCT')),
    ('SD', 'Sudan', ('Republic of the Sudan', 'SDN', 'Sudan')),
    ('SR', 'Suriname', ('Republic of Suriname', 'SUR', 'Suriname')),
    ('SJ', 'Svalbard und Jan Mayen', ('SJM', 'Svalbard and Jan Mayen', 'Svalbard und Jan Mayen')),
    ('SY', 'Syrien', ('SYR', 'Syria', 'Syrian Arab Republic', 'Syrien', 'Syrien, Arabische Republik')),
    ('ST', 'São Tomé und Príncipe', ('Democratic Republic of Sao Tome and Principe', 'STP', 'Sao Tome and Principe', 'São Tomé und Príncipe')),
    ('ZA', 'Südafrika', ('Republic of South Africa', 'South Africa', 'Südafrika', 'ZAF')),
    ('KR', 'Südkorea', ('KOR', 'Korea, Republic of', 'Korea, Republik', 'South Korea', 'Südkorea')),
    ('SS', 'Südsudan', ('Republic of South Sudan', 'SSD', 'South Sudan', 'Südsudan')),
    ('TJ', 'Tadschikistan', ('Republic of Tajikistan', 'TJK', 'Tadschikistan', 'Tajikistan')),
    ('TW', 'Taiwan', ('TWN', 'Taiwan', 'Taiwan, Chinesische Provinz', 'Taiwan, Province of China')),
    ('TZ', 'Tansania', ('TZA', 'Tansania', 'Tansania, Vereinigte Republik', 'Tanzania', 'Tanzania, United Republic of', 'United Republic of Tanzania')),
    ('TH', 'Thailand', ('Kingdom of Thailand', 'THA', 'Thailand')),
    ('TL', 'Timor-Leste', ('Democratic Republic of Timor-Leste', 'TLS', 'Timor-Leste')),
    ('TG', 'Togo', ('TGO', 'Togo', 'Togolese Republic')),
    ('TK', 'Tokelau', ('TKL', 'Tokelau')),
    ('TO', 'Tonga', ('Kingdom of Tonga', 'TON', 'Tonga')),
    ('TT', 'Trinidad und Tobago', ('Republic of Trinidad and Tobago', 'TTO', 'Trinidad and Tobago', 'Trinidad und Tobago')),
    ('TD', 'Tschad', ('Chad', 'Republic of Chad', 'TCD', 'Tschad')),
    ('CZ', 'Tschechien', ('CZE', 'Czech Republic', 'Czechia', 'Tschechien')),
    ('TN', 'Tunesien', ('Republic of Tunisia', 'TUN', 'Tunesien', 'Tunisia')),
    ('TM', 'Turkmenistan', ('TKM', 'Turkmenistan')),
    ('TC', 'Turks- und Caicosinseln', ('TCA', 'Turks and Caicos Islands', 'Turks- und Caicosinseln')),
    ('TV', 'Tuvalu', ('TUV', 'Tuvalu')),
    ('TR', 'Türkei', ('Republic of Türkiye', 'TUR', 'Türkei', 'Türkiye')),
    ('US', 'USA', ('USA', 'United States', 'United States of America', 'Vereinigte Staaten')),
    ('UG', 'Uganda', ('Republic of Uganda', 'UGA', 'Uganda')),
    ('UA', 'Ukraine', ('UKR', 'Ukraine')),
    ('HU', 'Ungarn', ('HUN', 'Hungary', 'Ungarn')),
    ('UM', 'United States Minor Outlying Islands', ('UMI', 'United States Minor Outlying Islands')),
    ('UY', 'Uruguay', ('Eastern Republic of Uruguay', 'URY', 'Uruguay')),
    ('UZ', 'Usbekistan', ('Republic of Uzbekistan', 'UZB', 'Usbekistan', 'Uzbekistan')),
    ('VU', 'Vanuatu', ('Republic of Vanuatu', 'VUT', 'Vanuatu')),
    ('VA', 'Vatikanstadt', ('Heiliger Stuhl (Staat Vatikanstadt)', 'Holy See (Vatican City State)', 'VAT', 'Vatikanstadt')),
    ('VE', 'Venezuela', ('Bolivarian Republic of Venezuela', 'VEN', 'Venezuela', 'Venezuela, Bolivarian Republic of', 'Venezuela, Bolivarische Republik')),
    ('AE', 'Vereinigte Arabische Emirate', ('ARE', 'United Arab Emirates', 'Vereinigte Arabische Emirate')),
    ('VN', 'Vietnam', ('Socialist Republic of Viet Nam', 'VNM', 'Viet Nam', 'Vietnam')),
    ('WF', 'Wallis und Futuna', ('WLF', 'Wallis and Futuna', 'Wallis und Futuna')),
    ('CX', 'Weihnachtsinseln', ('CXR', 'Christmas Island', 'Weihnachtsinseln')),
    ('EH', 'Westsahara', ('ESH', 'Western Sahara', 'Westsahara')),
    ('CF', 'Zentralafrikanische Republik', ('CAF', 'Central African Republic', 'Zentralafrikanische Republik')),
    ('CY', 'Zypern', ('CYP', 'Cyprus', 'Republic of Cyprus', 'Zypern')),
    ('EG', 'Ägypten', ('Arab Republic of Egypt', 'EGY', 'Egypt', 'Ägypten')),
    ('GQ', 'Äquatorialguinea', ('Equatorial Guinea', 'GNQ', 'Republic of Equatorial Guinea', 'Äquatorialguinea')),
    ('ET', 'Äthiopien', ('ETH', 'Ethiopia', 'Federal Democratic Republic of Ethiopia', 'Äthiopien')),
    ('AX', 'Åland-Inseln', ('ALA', 'Åland Islands', 'Åland-Inseln')),
    ('AT', 'Österreich', ('AUT', 'Austria', 'Republic of Austria', 'Österreich', 'Oesterreich')),
]

# Weitere Schreibweisen, die in den Quellen vorkommen
ALIASES: dict[str, str] = {
    "uk": "GB", "u.k.": "GB", "england": "GB", "scotland": "GB", "wales": "GB", "northern ireland": "GB",
    "great britain": "GB", "großbritannien": "GB", "britain": "GB",
    "us": "US", "u.s.": "US", "u.s.a.": "US", "united states of america": "US", "usa": "US", "estados unidos": "US",
    "uae": "AE", "emirates": "AE", "vae": "AE",
    "korea": "KR", "south korea": "KR", "republic of korea": "KR", "südkorea": "KR",
    "taipeh": "TW", "taipei": "TW", "chinese taipei": "TW",
    "vietnam sr": "VN", "viet nam": "VN",
    "slowakische republik": "SK", "tschechische republik": "CZ", "czech republic": "CZ",
    "holland": "NL", "the netherlands": "NL",
    "méxico": "MX", "mexiko": "MX", "españa": "ES", "brasil": "BR", "deutschland": "DE", "germany": "DE",
    "russland": "RU", "russia": "RU", "türkiye": "TR", "turkey": "TR", "türkei": "TR",
    "palästinensische gebiete": "PS", "palestinian territories": "PS",
    "hong kong": "HK", "hongkong": "HK", "macao": "MO",
    "elfenbeinküste": "CI", "ivory coast": "CI", "cote d'ivoire": "CI",
    "kongo": "CG", "dr kongo": "CD", "dr congo": "CD",
    "iran": "IR", "syria": "SY", "laos": "LA", "moldova": "MD", "bolivia": "BO", "venezuela": "VE", "tanzania": "TZ",
    "vatican": "VA", "brunei": "BN", "slovakia": "SK", "macedonia": "MK", "north macedonia": "MK",
}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


NAME_TO_CODE: dict[str, str] = {}
CODE_TO_NAME: dict[str, str] = {}
ALPHA3: dict[str, str] = {}
for _a2, _german, _names in COUNTRIES:
    CODE_TO_NAME[_a2] = _german
    for _n in _names:
        if len(_n) == 3 and _n.isupper():
            ALPHA3[_n] = _a2
        else:
            NAME_TO_CODE[_norm(_n)] = _a2
            NAME_TO_CODE[_strip_accents(_norm(_n))] = _a2
for _alias, _a2 in ALIASES.items():
    NAME_TO_CODE[_norm(_alias)] = _a2
    NAME_TO_CODE[_strip_accents(_norm(_alias))] = _a2
# Für die Suche im Fließtext ("Lehrkraft in Madrid, Spanien") nur Namen ab 5 Zeichen, längste zuerst
_IN_TEXT = re.compile(r"\b(" + "|".join(sorted((re.escape(n) for n in NAME_TO_CODE if len(n) >= 5), key=len, reverse=True)) + r")\b")


def code_from_text(text: str) -> str:
    """ISO-Kürzel aus einer Orts- oder Landangabe, leer wenn nichts erkannt."""
    if not text:
        return ""
    parts = [t.strip() for t in text.split(",") if t.strip()]
    for part in [text.strip()] + list(reversed(parts)):
        if part in ALPHA3:
            return ALPHA3[part]
        n = _norm(part)
        for candidate in (n, _strip_accents(n)):
            if candidate in NAME_TO_CODE:
                return NAME_TO_CODE[candidate]
    m = _IN_TEXT.search(_norm(text))
    return NAME_TO_CODE[m.group(1)] if m else ""


def _code_of(posting: Job) -> str:
    """Kürzel aus der Landangabe der Quelle, auch wenn sie selbst nur ein Kürzel ist ("CH" bei jobs.ch), sonst aus dem Ort. Im Ort steht
    "CH" auch für die Provinz Chieti."""
    stated = posting.country.strip()
    return stated if re.fullmatch(r"[A-Z]{2}", stated) and stated in CODE_TO_NAME else code_from_text(stated) or code_from_text(posting.place)


def country_of(posting: Job) -> str:
    """Deutscher Ländername. Ohne Angabe gilt eine Stelle als in Deutschland, wie in Stelle.im_ausland."""
    code = _code_of(posting)
    if code:
        return CODE_TO_NAME.get(code, code)
    if not posting.abroad:
        return "Deutschland"
    if posting.country.strip().lower() == "ort offen":
        return "Ort offen"
    return posting.country.strip().title()


def place_display(posting: Job) -> str:
    """Ort ohne doppelte Landangabe und ohne Regionskürzel, bei Stellen im Ausland mit deutschem Ländernamen:
    "Padova, VEN, Italy" wird zu "Padova · Italien"."""
    country = country_of(posting)
    parts = [t.strip() for t in (posting.place or "").split(",") if t.strip()]
    parts = [t for t in parts if not code_from_text(t) and not re.fullmatch(r"[A-Z0-9]{1,3}", t)]
    place = ", ".join(parts)
    if country == "Deutschland" or not country:
        return place or (posting.place or "")
    if not place or place.lower() == country.lower():
        return country
    return f"{place} · {country}"



def country_code(posting: Job) -> str:
    """ISO-Kürzel des Landes, "DE" für Stellen ohne Landangabe, wie country_of."""
    code = _code_of(posting)
    return code or ("" if posting.abroad else "DE")
