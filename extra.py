"""Modules ajoutés. Format : énoncé|bonne réponse|distracteur|distracteur|compétence|poids"""
RAW = {
"web": ("Web scraping", "py", """Bibliothèque pour analyser du HTML ?|BeautifulSoup|NumPy|Pillow|Parsing|1
Bibliothèque pour une requête HTTP ?|requests|math|csv|HTTP|1
Code HTTP de succès ?|200|404|500|HTTP|1
Code HTTP page introuvable ?|404|200|301|HTTP|1
Méthode qui renvoie tous les éléments ?|find_all|find|get|Parsing|2
Sélecteur CSS d'une classe prix ?|.prix|#prix|prix()|Parsing|2
Fichier qui indique les pages à éviter aux robots ?|robots.txt|index.html|setup.py|Éthique|2
Bonne pratique entre deux requêtes ?|Faire une pause|Accélérer|Ouvrir 1000 connexions|Éthique|2
Lire l'attribut d'un lien a ?|a['href']|a.text|a.name|Parsing|2
Outil pour une page générée en JavaScript ?|Selenium|BeautifulSoup seul|re|HTTP|3"""),
"pd": ("Pandas", "data", """Structure tabulaire de pandas ?|DataFrame|Tensor|Tuple|Structures|1
Structure à une dimension ?|Series|Panel|Set|Structures|1
Lire un fichier CSV ?|read_csv|open_table|load_csv|Fichiers|1
Voir les premières lignes ?|head()|top()|first_rows()|Exploration|1
Résumé statistique ?|describe()|summary()|stats()|Exploration|2
Supprimer les valeurs manquantes ?|dropna()|delna()|remove()|Nettoyage|2
Remplacer les valeurs manquantes ?|fillna()|setna()|replace_all()|Nettoyage|2
Regrouper par colonne ?|groupby()|cluster()|sortby()|Analyse|2
Fusionner deux tables sur une clé ?|merge()|append_key()|zip()|Analyse|3
Sélection par étiquette ?|loc|iloc|pos|Exploration|3"""),
"img": ("Traitement d'image", "py", """Bibliothèque d'images Python ?|Pillow|requests|smtplib|Bases|1
Plus petit élément d'une image ?|Pixel|Octet|Vecteur|Bases|1
Nombre de canaux d'une image RVB ?|3|1|2|Couleurs|1
Mode Pillow en niveaux de gris ?|L|RGB|G8|Couleurs|2
Valeur du noir sur 8 bits ?|0|255|128|Couleurs|1
Changer les dimensions ?|resize|rotate|crop|Transformations|1
Découper une zone ?|crop|resize|flip|Transformations|1
Filtre qui adoucit une image ?|Flou gaussien|Détection de contours|Seuillage|Filtres|2
Méthode de détection de contours ?|Canny|K-means|Huffman|Filtres|3
Image binaire à partir d'un gris ?|Seuillage|Rotation|Compression|Filtres|3"""),
"mail": ("Automatisation des e-mails", "py", """Module standard pour envoyer des mails ?|smtplib|imaplib|poplib|Protocoles|1
Protocole d'envoi ?|SMTP|IMAP|FTP|Protocoles|1
Protocole de lecture d'une boîte ?|IMAP|SMTP|SSH|Protocoles|2
Classe pour construire un message ?|EmailMessage|MailText|Envelope|Messages|1
Joindre un fichier ?|add_attachment|add_file|attach_path|Messages|2
En-tête du destinataire ?|To|From|Subject|Messages|1
Chiffrer une connexion SMTP ?|starttls|encrypt|secure|Sécurité|2
Où garder un mot de passe ?|Hors du code source|Dans le script|Dans le README|Sécurité|3
Accès SMTP Gmail recommandé ici ?|Mot de passe d'application|Mot de passe principal|Aucun mot de passe|Sécurité|2
Outil pour planifier une tâche Linux ?|cron|grep|chmod|Automatisation|2"""),
}
INFO = {"web": ("Intermédiaire", "requests, BeautifulSoup et bonnes pratiques."),
        "pd": ("Intermédiaire", "DataFrames, nettoyage et regroupements."),
        "img": ("Avancé", "Pixels, transformations et filtres avec Pillow."),
        "mail": ("Projet", "smtplib, pièces jointes et planification.")}
LESSONS = {
"web": [("Télécharger", "Vérifiez le code de réponse avant de lire la page.", "r = requests.get(url, timeout=10)\nr.raise_for_status()"),
        ("Extraire", "BeautifulSoup permet de chercher des balises et des classes.", "soup = BeautifulSoup(r.text, 'html.parser')\nprix = soup.select('.prix')"),
        ("Respecter", "Lisez robots.txt et les conditions du site, puis espacez les requêtes.", "time.sleep(2)")],
"pd": [("Charger", "Un DataFrame est un tableau avec des colonnes nommées.", "df = pd.read_csv('notes.csv')\ndf.head()"),
       ("Nettoyer", "Traitez les valeurs manquantes avant de calculer.", "df['note'] = df['note'].fillna(0)"),
       ("Analyser", "groupby résume les données par catégorie.", "df.groupby('classe')['note'].mean()")],
"img": [("Ouvrir", "Une image est une grille de pixels.", "img = Image.open('photo.jpg')\nprint(img.size, img.mode)"),
        ("Transformer", "Redimensionnez, découpez ou passez en gris.", "gris = img.resize((300, 200)).convert('L')"),
        ("Filtrer", "Les filtres adoucissent ou font ressortir les contours.", "flou = img.filter(ImageFilter.GaussianBlur(2))")],
"mail": [("Composer", "EmailMessage contient les en-têtes et le texte.", "msg = EmailMessage()\nmsg['To'] = 'a@example.com'"),
         ("Envoyer", "Chiffrez la connexion et gardez le secret hors du code.", "s.starttls(context=ssl.create_default_context())"),
         ("Planifier", "cron ou le Planificateur de tâches lance un script à heure fixe.", "0 8 * * 1 python rappel.py")],
}
WHY = {
"web": ["BeautifulSoup transforme le HTML en arbre.", "requests envoie les requêtes HTTP.", "200 signifie OK.", "404 : ressource introuvable.", "find renvoie seulement le premier.",
        "Le point désigne une classe.", "robots.txt exprime les règles pour les robots.", "Cela évite de surcharger le serveur.", "Les attributs se lisent comme un dictionnaire.", "Selenium pilote un vrai navigateur."],
"pd": ["Le DataFrame a des lignes et des colonnes.", "Une Series est une colonne.", "read_csv crée un DataFrame.", "head montre 5 lignes par défaut.", "describe donne moyenne, écart type, etc.",
       "dropna retire les lignes incomplètes.", "fillna remplit les trous.", "groupby regroupe avant d'agréger.", "merge joint sur des colonnes communes.", "loc utilise les étiquettes, iloc les positions."],
"img": ["Pillow ouvre et modifie les images.", "Le pixel est le point élémentaire.", "Rouge, vert et bleu.", "L stocke la luminance.", "0 est noir, 255 blanc.",
        "resize change la taille.", "crop extrait un rectangle.", "Le flou moyenne les pixels voisins.", "Canny repère les variations fortes.", "Chaque pixel devient noir ou blanc selon un seuil."],
"mail": ["smtplib parle le protocole SMTP.", "SMTP sert à expédier.", "IMAP consulte la boîte sur le serveur.", "EmailMessage structure le message.", "add_attachment ajoute la pièce jointe.",
         "To indique le destinataire.", "starttls active le chiffrement.", "Un secret dans le code peut fuiter.", "Il se révoque sans changer le mot de passe principal.", "cron exécute des commandes planifiées."],
}
