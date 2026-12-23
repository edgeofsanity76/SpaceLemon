"""Names that go with the place somebody lives: a name for a home, and a home for a name. Written with plain letters, because the names
are also names of files."""
import random
import re

# countries | first names of women | first names of men | last names. A last name stands in one row only, so it tells where somebody is from
ROWS = """England | Alice Beatrice Charlotte Edith Eleanor Florence Harriet Imogen Matilda Rosalind Winifred Violet | Arthur Edmund Graham Hugh Miles Oliver Percival Rupert Simon Theodore | Ashdown Bramley Cartwright Fairfax Hartley Holloway Lockwood Pemberton Ravenscroft Thornbury Whitlock Wycliffe
Scotland | Ailsa Catriona Eilidh Fiona Isla Kirsty Mairi Morag Rhona Skye | Alasdair Angus Callum Duncan Euan Fergus Hamish Lachlan | Abercrombie Buchanan Drummond Galbraith Kinnaird Lennox MacAlister Mackintosh Sinclair Urquhart
Ireland | Aisling Aoife Bridget Ciara Deirdre Grainne Maeve Niamh Roisin Sinead | Cormac Declan Eoin Finbar Liam Oisin Ronan Seamus | Brannigan Callaghan Donnelly Fitzgerald Gallagher Kilbride Moriarty Rafferty Sweeney Tierney
Wales | Angharad Bronwen Carys Eluned Ffion Gwen Megan Nerys Rhiannon Sian | Emrys Gareth Gethin Idris Ieuan Owain Rhys Tudor | Bevan Cadwallader Glyndwr Gwynne Llewellyn Maddocks Prosser Pryce Trahern Vaughan
USA | Abigail Clara Daisy Georgia Hazel June Loretta Mae Savannah Shelby Sadie Willa | Austin Caleb Clayton Dallas Ezra Jesse Levi Silas Wesley Wyatt | Calloway Carver Colton Dalton Harlan Hollis McCoy Rutledge Sawyer Stockton Tucker Whitaker
Canada | Audrey Claire Heather Josie Lauren Nora Paige Tessa | Bennett Colin Gordon Lucas Nathan Trevor | Beaumont Bouchard Gagnon Kingsley Lavallee Pelletier Thibault Tremblay
Australia, New Zealand | Adelaide Bonnie Gemma Holly Kylie Matilda Ruby Sienna Tahlia Zoe | Angus Brett Cooper Darcy Flynn Jarrah Lachlan Mitchell | Banfield Dunstan Hargraves Kerrigan Macarthur Merrick Paterson Wentworth Whitlam Yarrow
South Africa | Annika Ayanda Lerato Liezel Naledi Nomsa Thandi Zanele | Andile Dirk Johan Pieter Sipho Thabo | Botha Dlamini Khumalo Mokoena Naude Ndlovu Pretorius Venter
Bahamas, Jamaica | Althea Coralie Delphine Gloria Kaya Marva Odette Shanice | Desmond Errol Leroy Marlon Winston Zion | Bethel Braithwaite Campbell Darville Knowles Redwake Rolle Tulloch
France, Monaco, Belgium | Adele Amelie Camille Celeste Clemence Elodie Genevieve Juliette Margaux Noemie Sylvie Vivienne | Antoine Bastien Etienne Gaspard Jules Laurent Lucien Mathieu Olivier Remy | Beauchamp Chevalier Delacroix Dubois Fontaine Girard Lambert Marchand Moreau Renaud Rousseau Vasseur
Germany, Austria, Switzerland | Anneliese Frieda Greta Hannelore Ingrid Katharina Liesl Lotte Mathilde Ursula | Anton Dieter Emil Friedrich Klaus Konrad Matthias Otto Stefan Wolfgang | Adler Brandt Engel Falkenberg Hoffmann Kessler Lindner Reinhardt Steiner Vogel Wagner Zimmermann
Netherlands | Anouk Femke Fleur Hanneke Lotte Maaike Marijke Sanne | Bram Casper Daan Joost Pieter Willem | Bakker Dekker Hoekstra Kuiper Mulder Smit Veenstra Visser
Spain, Mexico, Argentina, Cuba, Peru | Alma Carmen Catalina Dolores Esperanza Graciela Ines Isabel Lucia Marisol Paloma Valentina | Alejandro Diego Emilio Esteban Javier Joaquin Mateo Rafael Santiago Tomas | Aguilar Cortez Delgado Fuentes Herrera Marquez Navarro Ortega Quintana Salazar Vargas Zamora
Portugal, Brazil | Beatriz Fernanda Ines Joana Leonor Luana Mariana Rita Thais Yara | Caio Duarte Goncalo Joao Miguel Rui Thiago Vasco | Almeida Barbosa Cardoso Carvalho Figueira Monteiro Oliveira Pereira Ribeiro Teixeira
Italy | Alessia Bianca Chiara Eleonora Francesca Giulia Ludovica Ottavia Serena Viola | Alessandro Dante Enzo Fabrizio Lorenzo Luca Matteo Riccardo | Bellini Conti Ferrara Galli Lombardi Marchetti Moretti Rinaldi Santoro Visconti
Greece | Anthea Calliope Daphne Eleni Ianthe Kassandra Melina Phaedra Thalia Xanthe | Alexandros Andreas Dimitri Kostas Leandros Nikos Stavros Theo | Angelis Demetriou Galanis Karras Kostopoulos Laskaris Markou Pappas Stavrou Vassilakis
Sweden | Annika Astrid Ebba Elsa Freja Linnea Maja Saga Signe Tilda | Anders Axel Gustav Henrik Lars Magnus Nils Sven | Bergstrom Dahlberg Ekstrom Hallstrom Lindqvist Nordin Sandberg Sjoberg Wallin Winterqvist
Norway | Astrid Dagny Ingrid Liv Ragnhild Sigrid Solveig Synne | Eirik Haakon Leif Odd Sigurd Torvald | Fjeld Haugen Holm Lund Nygaard Solberg Strand Thorsen
Iceland | Asta Bjork Edda Gudrun Halla Hildur Katla Sigga | Baldur Bjarni Einar Gunnar Orri Snorri | Briem Hafstein Jokulsson Kvaran Nordal Stephensen Thorarensen Thorlacius
Estonia | Anneli Kadri Kersti Liina Maarja Piret Reet Triin | Jaan Kalev Mart Priit Rein Toomas | Ilves Kask Koppel Kuusk Laur Lepik Rebane Tamm
Poland | Agnieszka Danuta Ewa Halina Jadwiga Kasia Magda Zofia | Bartek Jacek Janusz Kazimierz Marek Tomasz | Dabrowska Gorska Kaminski Kowal Lisowska Mazur Nowak Wolny
Czechia | Alzbeta Bozena Dana Hana Jitka Lenka Milena Zdenka | Jiri Karel Milos Pavel Radek Vaclav | Benes Cerny Dvorak Havel Kolar Novotny Prochazka Zeman
Romania | Anca Daciana Doina Ileana Ioana Mirela Sorina Viorica | Bogdan Costin Horia Mihai Radu Vlad | Albescu Balan Codreanu Dragomir Ionescu Lupescu Popescu Vasilescu
Turkey | Aylin Defne Elif Leyla Meltem Nazli Selin Zeynep | Can Emre Kerem Mert Orhan Yusuf | Aksoy Arslan Celik Demir Kaplan Ozturk Sahin Yildiz
Egypt, Morocco, Jordan, Oman | Amira Dalia Farida Layla Nadia Noor Rania Salma Yasmin Zahra | Amir Faris Hassan Karim Omar Rashid Samir Tariq | Benali Darwish Fakhoury Haddad Khalil Mansour Nassar Qasim Rahman Zaki
Kenya | Achieng Akinyi Makena Njeri Wambui Wanjiru Zawadi Nyambura | Baraka Jabari Kamau Kiprono Mwangi Otieno | Cheruiyot Gathoni Karanja Kariuki Kimani Njoroge Odhiambo Wekesa
Nigeria | Adaeze Amara Chioma Folake Ifeoma Ngozi Temitope Yetunde | Babatunde Chidi Emeka Kunle Obinna Tunde | Adebayo Adeyemi Balogun Eze Nwosu Okafor Okonkwo Olawale
India | Ananya Devika Isha Kavya Lakshmi Meera Nandini Priya Saanvi Tara | Aditya Arjun Dev Kabir Rohan Sanjay Varun Vikram | Banerjee Chatterjee Desai Iyer Kapoor Malhotra Mehta Nair Rao Sharma
Nepal | Anjali Bimala Dolma Laxmi Pema Sabina Sunita Yangchen | Bikash Dorje Kiran Pasang Prakash Tenzing | Basnet Bhandari Gurung Karki Rai Sherpa Tamang Thapa
Japan | Akane Ayame Chiyo Emi Hanako Haruka Kaede Keiko Michiko Natsuki Sakura Yukiko | Akira Daichi Haruto Hiroshi Kaito Kenji Makoto Ren Takeshi Yuto | Fujimoto Hayashi Ishikawa Kobayashi Kurosawa Matsuda Nakamura Okada Sato Shimizu Tanaka Yamamoto
South Korea | Bora Eunji Hyejin Jiwoo Minseo Nari Seoyeon Soojin Yuna Yejin | Hyunwoo Jihoon Joon Minho Seojun Taeyang | Baek Cho Choi Hwang Jeong Kwon Noh Seo Shin Yoon
China | Fen Hui Jiahui Lihua Meiling Qing Xiaoling Xiulan Yan Yulan | Bowen Haoran Jianyu Junjie Weimin Zihan | Chen Huang Leung Liu Ng Wang Wong Xu Zhang Zhao
Philippines | Amihan Bituin Dalisay Ligaya Luningning Marikit Mayumi Tala | Arnel Bayani Crisanto Dakila Jomar Rodel | Bautista Dimaculangan Macaraeg Magsaysay Manalo Pangilinan Salonga Tolentino
Thailand | Anong Busaba Kanya Malee Nanthida Pimchanok Siriporn Sunisa | Anan Chaiwat Kittisak Narong Somchai Thanawat | Boonmee Chaiyasit Rattanakorn Saetang Srisai Suwannarat Thongchai Wongsakul
Vietnam | Hoa Huong Lan Linh Mai Ngoc Phuong Thuy | Bao Duc Khanh Minh Quang Tuan | Bui Dang Hoang Nguyen Pham Phan Tran Truong
Malaysia, Singapore | Huiling Jiaying Kaixin Peishan Shumin Wenhui Xinyi Yiting | Boonkeat Jiahao Junhao Kokwei Weijie Zhiwei | Chua Goh Koh Lim Ong Tan Teo Yeo
Indonesia | Ayu Citra Dewi Intan Kartika Melati Putri Ratna | Adi Bagus Budi Eka Surya Wayan | Hidayat Kusuma Pratama Santoso Setiawan Siregar Wibowo Wijaya"""
CITIES = ("Hamburg, Germany", "Krakow, Poland", "Naples, Italy", "Seville, Spain", "Granada, Spain", "Oaxaca, Mexico", "Lima, Peru", "Porto, Portugal", "Salvador, Brazil", "Gothenburg, Sweden", "Oslo, Norway", "Tartu, Estonia", "Kingston, Jamaica", "Wellington, New Zealand", "Durban, South Africa", "Mombasa, Kenya", "Jaipur, India", "Pokhara, Nepal",
          "Busan, South Korea", "Shanghai, China", "Izmir, Turkey", "Ghent, Belgium", "Lyon, France", "Salzburg, Austria", "Utrecht, Netherlands", "Galway, Ireland", "Swansea, Wales", "Thessaloniki, Greece", "Vancouver, Canada", "Savannah, USA", "Amman, Jordan", "Cluj, Romania", "Brno, Czechia", "Abuja, Nigeria",
          "Cusco, Peru", "Nairobi, Kenya", "Kathmandu, Nepal", "Cairo, Egypt", "Luxor, Egypt", "Alexandria, Egypt", "Rio de Janeiro, Brazil", "Tokyo, Japan", "Seoul, South Korea", "Hong Kong, China", "Osaka, Japan", "Marrakesh, Morocco", "Petra, Jordan", "Muscat, Oman", "Kyoto, Japan", "Kanazawa, Japan", "Nara, Japan", "Varanasi, India", "Nassau, Bahamas", "Port Royal, Jamaica", "Havana, Cuba", "Mexico City, Mexico", "Buenos Aires, Argentina", "Cape Town, South Africa", "Lagos, Nigeria", "Istanbul, Turkey", "Mumbai, India")  # more homes for a name
# where somebody new comes from: only these. A name or a home that the person typed, or a character that is there already, can be from anywhere
NEW = {x.lower() for x in ("England", "Scotland", "Ireland", "Wales", "USA", "Canada", "Australia", "New Zealand", "France", "Monaco", "Belgium", "Germany", "Austria", "Switzerland", "Netherlands", "Spain", "Portugal", "Italy", "Greece",
                            "Sweden", "Norway", "Iceland", "Estonia", "Poland", "Czechia", "Romania", "Japan", "South Korea", "Philippines", "Thailand", "Vietnam", "Malaysia", "Singapore", "Indonesia")}


# How often a skin tone is drawn at random for somebody from a country: pale, fair, tan, dark, very dark. Every country has all kinds of people, so
# these are only what is seen most there, and a tone that the person chose always stays.
SKINS = ("pale skin", "fair skin", "tan", "dark skin", "very dark skin")
SHADES = {(4, 6, 1, 0, 0): "Scotland, Ireland, Wales, Sweden, Norway, Iceland, Estonia, Finland, Denmark, Latvia, Lithuania, Poland, Czechia, Slovakia, Russia, Ukraine",
          (3, 6, 1, 1, 0): "England, UK, United Kingdom, Germany, Austria, Switzerland, Netherlands, Belgium, Canada",
          (2, 6, 2, 1, 0): "France, Monaco, Australia, New Zealand, Hungary, Romania, Bulgaria, Serbia, Croatia",
          (2, 5, 3, 3, 0): "USA, United States",
          (3, 7, 1, 0, 0): "Japan, South Korea, China, Taiwan",
          (0, 5, 5, 0, 0): "Spain, Italy, Greece, Portugal, Argentina, Chile, Turkey",
          (0, 2, 6, 1, 0): "Mexico, Peru, Colombia, Venezuela, Iran, Lebanon, Jordan, Oman, Egypt, Morocco, Tunisia, Algeria, Saudi Arabia, Syria, Iraq",
          (1, 5, 4, 1, 0): "Singapore",
          (0, 2, 6, 2, 0): "Nepal, Thailand, Vietnam, Philippines, Indonesia, Malaysia, Cambodia",
          (0, 1, 5, 5, 0): "India, Pakistan, Bangladesh, Sri Lanka",
          (0, 3, 5, 4, 0): "Brazil, Cuba, Dominican Republic",
          (0, 0, 2, 7, 2): "Jamaica, Bahamas, Barbados, Haiti",
          (0, 2, 2, 6, 2): "South Africa",
          (0, 0, 0, 6, 4): "Kenya, Nigeria, Ghana, Ethiopia, Senegal, Tanzania, Uganda, Cameroon, Zimbabwe"}
SHADE = {x.strip().lower(): dict(zip(SKINS, many)) for many, lands in SHADES.items() for x in lands.split(",")}


class Row:
    def __init__(self, line):
        lands, *names = (x.strip() for x in line.split("|"))
        self.lands = [x.strip() for x in lands.split(",")]
        self.women, self.men, self.last = (x.split() for x in names)


SETS = [Row(x) for x in ROWS.splitlines()]


def land(home):
    """The country of a home such as "Kyoto, Japan"."""
    return str(home or "").rsplit(",", 1)[-1].strip().lower()


def from_(home):
    return next((s for s in SETS if land(home) in (x.lower() for x in s.lands)), None)


def of(name):
    """Where a name comes from. The last name decides, then the first one when only one place has it."""
    w = [x.lower() for x in re.findall(r"[^\W\d_]+", str(name or ""))]
    if not w:
        return None
    if len(w) > 1 and (s := next((s for s in SETS if w[-1] in (x.lower() for x in s.last)), None)):
        return s
    got = [s for s in SETS if w[0] in (x.lower() for x in (*s.women, *s.men))]
    return got[0] if len(got) == 1 else None


def homes(name, wanted, everywhere):
    """The homes that fit a name: of the wanted ones, or else anywhere in the right country. All the wanted ones for a name that is not known."""
    s = of(name)
    if not s:
        return wanted
    lands = [x.lower() for x in s.lands]
    here = lambda some: [x for x in some if land(x) in lands]
    some = here(dict.fromkeys((*everywhere, *CITIES)))
    return here(wanted) or [x for x in some if land(x) in NEW] or some or wanted


def tone(home, r=random):
    """A skin tone for somebody who lives there."""
    many = SHADE.get(land(home)) or dict.fromkeys(SKINS[:4], 1)
    return r.choices(list(many), list(many.values()))[0]


def common(skin, home, least=2):
    """Is this skin tone often seen there? Yes for a country that is not known, and for something like blue skin. least=1: is it drawn at all?"""
    many = SHADE.get(land(home))
    return not many or skin not in many or many[skin] >= least


def new(used, man=False, home="", cities=(), r=random):
    """A first and last name that is not in use. home: where they live, if that is known; cities: where they could live"""
    s, sets = from_(home), [x for x in SETS if land(x.lands[0]) in NEW]
    for n in range(400):
        x = s if s and n < 200 else from_(r.choice(cities)) if cities and n < 300 else r.choice(sets)
        if x and (name := f"{r.choice(x.men if man else x.women)} {r.choice(x.last)}").lower() not in used:
            return name
    return ""
