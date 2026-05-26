"""
nlp/corpus.py — Corpus trilingue FR + AR + Darija (Maroc)
7 intentions × ~40 exemples = ~280 documents
Intentions: LEAVE, SALARY, ASSIGNMENT, CONTRACT, LOGISTICS, PROFILE, GENERAL
"""

CORPUS = [

    # ══════════════════════════════════════════
    #  LEAVE — إجازة / Congés / عطلة
    # ══════════════════════════════════════════
    ("LEAVE", "Combien de jours de congé me restent-il ?"),
    ("LEAVE", "Quel est mon solde de congés ?"),
    ("LEAVE", "Mes jours de repos disponibles"),
    ("LEAVE", "Combien de jours de vacances j'ai encore ?"),
    ("LEAVE", "Mon solde congé payé actuel"),
    ("LEAVE", "Jours de congé pris cette année"),
    ("LEAVE", "Combien de jours ai-je planifié"),
    ("LEAVE", "Jours de repos restants"),
    ("LEAVE", "Solde de mes congés annuels"),
    ("LEAVE", "Je veux savoir mes congés disponibles"),
    ("LEAVE", "Mes jours de vacances restants"),
    ("LEAVE", "Congés acquis non pris"),
    ("LEAVE", "Combien de jours de congé j'ai utilisé"),
    ("LEAVE", "Nombre de jours planifiés congé"),
    ("LEAVE", "Mon capital congés cette année"),
    ("LEAVE", "Solde annuel des jours de congé"),
    ("LEAVE", "كم يوم إجازة تبقى لي؟"),
    ("LEAVE", "ما هو رصيد إجازاتي؟"),
    ("LEAVE", "كم يوم أخذت من الإجازة؟"),
    ("LEAVE", "أريد معرفة رصيد عطلتي السنوية"),
    ("LEAVE", "الأيام المتاحة للإجازة"),
    ("LEAVE", "هل لدي إجازة متبقية؟"),
    ("LEAVE", "رصيد الإجازات المدفوعة"),
    ("LEAVE", "عطلتي السنوية كم يوم"),
    # Darija
    ("LEAVE", "chhal mn yom a3ndi mn l3otla?"),
    ("LEAVE", "wach bqaw liya iyam d l3otla?"),
    ("LEAVE", "bghit n3ref rssid dial 3otlti"),
    ("LEAVE", "kach iyam matkhdhomch"),
    ("LEAVE", "chhal mn yom khdit min l3otla"),
    ("LEAVE", "l3otla dyali fin hiya"),

    # ══════════════════════════════════════════
    #  SALARY — راتب / Salaire / راتب
    # ══════════════════════════════════════════
    ("SALARY", "Quand est versé mon salaire ?"),
    ("SALARY", "Quel est mon salaire de base ?"),
    ("SALARY", "Mes primes ce mois-ci"),
    ("SALARY", "Date de virement de ma paie"),
    ("SALARY", "Montant de mon bulletin de salaire"),
    ("SALARY", "Mon salaire brut mensuel"),
    ("SALARY", "Quand je reçois mon virement ?"),
    ("SALARY", "Mes indemnités et primes mensuelles"),
    ("SALARY", "Date de paiement salaire"),
    ("SALARY", "Mon dernier virement bancaire"),
    ("SALARY", "Combien je gagne par mois ?"),
    ("SALARY", "Montant prime terrain mensuel"),
    ("SALARY", "Rémunération totale mensuelle"),
    ("SALARY", "Quel est mon salaire net ?"),
    ("SALARY", "Montant total brut avec primes"),
    ("SALARY", "Bulletin de paie mensuel détails"),
    ("SALARY", "متى يُصرف راتبي هذا الشهر؟"),
    ("SALARY", "ما هو راتبي الأساسي؟"),
    ("SALARY", "كم مبلغ العلاوات التي أستحقها؟"),
    ("SALARY", "موعد تحويل الراتب"),
    ("SALARY", "ما هو أجري الشهري؟"),
    ("SALARY", "متى سأستلم الراتب؟"),
    ("SALARY", "كم يبلغ دخلي الشهري؟"),
    # Darija
    ("SALARY", "imta ghadi yji lfilaous?"),
    ("SALARY", "chhal hwa ratibi?"),
    ("SALARY", "filaous dyali mta kayji?"),
    ("SALARY", "chhal kayjib had chhour?"),
    ("SALARY", "wach zad ratibi?"),
    ("SALARY", "bghit n3ref mouch lifilaous dyali"),
    ("SALARY", "prime dialti chhiya?"),

    # ══════════════════════════════════════════
    #  ASSIGNMENT — مهمة / Affectation
    # ══════════════════════════════════════════
    ("ASSIGNMENT", "Où suis-je affecté actuellement ?"),
    ("ASSIGNMENT", "Quel est mon site actuel ?"),
    ("ASSIGNMENT", "Ma mission en cours"),
    ("ASSIGNMENT", "Quel chantier je travaille ?"),
    ("ASSIGNMENT", "Mon affectation actuelle"),
    ("ASSIGNMENT", "Quelle est ma zone d'intervention ?"),
    ("ASSIGNMENT", "Projet sur lequel je travaille"),
    ("ASSIGNMENT", "Quel client suis-je affecté ?"),
    ("ASSIGNMENT", "Durée de ma mission actuelle"),
    ("ASSIGNMENT", "Code de mon affectation"),
    ("ASSIGNMENT", "Où je dois aller travailler ?"),
    ("ASSIGNMENT", "Ma ville de mission"),
    ("ASSIGNMENT", "Dates de mon affectation"),
    ("ASSIGNMENT", "أين أنا معين حالياً؟"),
    ("ASSIGNMENT", "ما هي مهمتي الحالية؟"),
    ("ASSIGNMENT", "في أي موقع أعمل الآن؟"),
    ("ASSIGNMENT", "مكان مأموريتي الحالية"),
    ("ASSIGNMENT", "تاريخ بداية ونهاية المهمة"),
    # Darija
    ("ASSIGNMENT", "fin ana mwajjah daba?"),
    ("ASSIGNMENT", "fin khdma dyali daba?"),
    ("ASSIGNMENT", "wach machi l client mzyan?"),
    ("ASSIGNMENT", "fin ghadi nkhdm had chhhour?"),
    ("ASSIGNMENT", "lmission dyali fin hiya?"),

    # ══════════════════════════════════════════
    #  CONTRACT — عقد / Contrat
    # ══════════════════════════════════════════
    ("CONTRACT", "Quand expire mon contrat ?"),
    ("CONTRACT", "Mon type de contrat"),
    ("CONTRACT", "CDI ou CDD ?"),
    ("CONTRACT", "Date de fin de mon contrat"),
    ("CONTRACT", "Mon contrat de travail actuel"),
    ("CONTRACT", "Quelle est la durée de mon contrat ?"),
    ("CONTRACT", "Date d'embauche"),
    ("CONTRACT", "Mon département de rattachement"),
    ("CONTRACT", "Statut de mon contrat"),
    ("CONTRACT", "متى ينتهي عقدي؟"),
    ("CONTRACT", "نوع عقد العمل الخاص بي"),
    ("CONTRACT", "ما هو نوع تعاقدي؟"),
    ("CONTRACT", "تاريخ التوظيف"),
    ("CONTRACT", "بداية ونهاية العقد"),
    # Darija
    ("CONTRACT", "imta kaysel 3qdi?"),
    ("CONTRACT", "3aqdi CDI wla CDD?"),
    ("CONTRACT", "kifash hwa 3qdi?"),
    ("CONTRACT", "wach 3ndi 3qd dima?"),
    ("CONTRACT", "mata bdat khdmti?"),

    # ══════════════════════════════════════════
    #  LOGISTICS — لوجستيك / Véhicule
    # ══════════════════════════════════════════
    ("LOGISTICS", "Quel véhicule m'est attribué ?"),
    ("LOGISTICS", "Ma voiture de service"),
    ("LOGISTICS", "Immatriculation de mon véhicule"),
    ("LOGISTICS", "Quand expire mon permis de conduire ?"),
    ("LOGISTICS", "Date de ma visite technique"),
    ("LOGISTICS", "Ma carte carburant"),
    ("LOGISTICS", "Véhicule de fonction"),
    ("LOGISTICS", "Mon téléphone professionnel"),
    ("LOGISTICS", "Équipements mis à disposition"),
    ("LOGISTICS", "ما هي السيارة المخصصة لي؟"),
    ("LOGISTICS", "موعد انتهاء رخصة القيادة"),
    ("LOGISTICS", "المعاينة التقنية للسيارة"),
    ("LOGISTICS", "بطاقة الوقود"),
    # Darija
    ("LOGISTICS", "wach 3ndi tomobil d lkhidma?"),
    ("LOGISTICS", "ma hiya tiyara dyali?"),
    ("LOGISTICS", "permis dyali imta kaysel?"),
    ("LOGISTICS", "visite technique fin hiya?"),
    ("LOGISTICS", "carte carburant 3ndi?"),

    # ══════════════════════════════════════════
    #  PROFILE — بروفيل / Profil employé
    # ══════════════════════════════════════════
    ("PROFILE", "Mon profil"),
    ("PROFILE", "Mes informations personnelles"),
    ("PROFILE", "Mon poste actuel"),
    ("PROFILE", "Mon département"),
    ("PROFILE", "Mon email professionnel"),
    ("PROFILE", "Mon numéro de téléphone"),
    ("PROFILE", "Ma fiche employé"),
    ("PROFILE", "Qui suis-je dans le système ?"),
    ("PROFILE", "Mon ancienneté"),
    ("PROFILE", "معلوماتي الشخصية"),
    ("PROFILE", "بياناتي في النظام"),
    ("PROFILE", "وظيفتي الحالية"),
    ("PROFILE", "قسمي"),
    # Darija
    ("PROFILE", "bghit n3ref ma3loumat dyali"),
    ("PROFILE", "chkoun ana fl nidham?"),
    ("PROFILE", "poste dyali?"),
    ("PROFILE", "ma3loumat dial profil dyali"),

    # ══════════════════════════════════════════
    #  GENERAL — عام / Général
    # ══════════════════════════════════════════
    ("GENERAL", "Bonjour"),
    ("GENERAL", "Salut"),
    ("GENERAL", "Aide"),
    ("GENERAL", "Que peux-tu faire ?"),
    ("GENERAL", "Comment tu marches ?"),
    ("GENERAL", "Quelles informations peux-tu me donner ?"),
    ("GENERAL", "Merci"),
    ("GENERAL", "Au revoir"),
    ("GENERAL", "مرحبا"),
    ("GENERAL", "مساء الخير"),
    ("GENERAL", "شكراً"),
    ("GENERAL", "ماذا تستطيع أن تفعل؟"),
    ("GENERAL", "وداعاً"),
    # Darija
    ("GENERAL", "labas"),
    ("GENERAL", "salam"),
    ("GENERAL", "chkoun nta?"),
    ("GENERAL", "chno tqder dir?"),
    ("GENERAL", "3afak 3awni"),
    ("GENERAL", "choukran"),
    ("GENERAL", "bslama"),
]
