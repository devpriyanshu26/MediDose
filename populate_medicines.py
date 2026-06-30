import sqlite3

conn = sqlite3.connect('C:/Users/DELL/OneDrive/Desktop/MediDose/medidose.db')
conn.row_factory = sqlite3.Row
c = conn.cursor()

# Create medicine_reference table for autocomplete suggestions
c.execute('''
    CREATE TABLE IF NOT EXISTS medicine_reference (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        generic_name TEXT,
        brand TEXT,
        strength TEXT,
        dosage_form TEXT,
        manufacturer TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
''')

# Create index for fast autocomplete search
c.execute('CREATE INDEX IF NOT EXISTS idx_medicine_name ON medicine_reference(name)')
c.execute('CREATE INDEX IF NOT EXISTS idx_medicine_generic ON medicine_reference(generic_name)')

# 150+ common medicines used in India with details
medicines = [
    # Analgesics/Antipyretics
    ("Paracetamol", "Paracetamol", "Calpol", "500mg", "Tablet", "GSK"),
    ("Paracetamol", "Paracetamol", "Crocin", "500mg", "Tablet", "GSK"),
    ("Paracetamol", "Paracetamol", "Dolo", "650mg", "Tablet", "Micro Labs"),
    ("Paracetamol", "Paracetamol", "Metacin", "500mg", "Tablet", "Cipla"),
    ("Paracetamol", "Paracetamol", "P-500", "500mg", "Tablet", "Intas"),
    ("Ibuprofen", "Ibuprofen", "Brufen", "400mg", "Tablet", "Abbott"),
    ("Ibuprofen", "Ibuprofen", "Ibugesic", "200mg", "Tablet", "Cipla"),
    ("Ibuprofen", "Ibuprofen", "Combiflam", "400mg", "Tablet", "Sanofi"),
    ("Diclofenac", "Diclofenac Sodium", "Voveran", "50mg", "Tablet", "Novartis"),
    ("Diclofenac", "Diclofenac Sodium", "Dicloran", "50mg", "Tablet", "Dr. Reddy's"),
    ("Diclofenac", "Diclofenac Sodium", "Diclofenac", "75mg", "Injection", "Multiple"),
    ("Aceclofenac", "Aceclofenac", "Zerodol", "100mg", "Tablet", "Ipca Labs"),
    ("Aceclofenac", "Aceclofenac", "Hifenac", "100mg", "Tablet", "Serum Institute"),
    ("Nimesulide", "Nimesulide", "Nise", "100mg", "Tablet", "Dr. Reddy's"),
    ("Nimesulide", "Nimesulide", "Nimulid", "100mg", "Tablet", "Panacea Biotec"),
    ("Aspirin", "Acetylsalicylic Acid", "Ecosprin", "75mg", "Tablet", "USV"),
    ("Aspirin", "Acetylsalicylic Acid", "Loprin", "75mg", "Tablet", "Unichem"),
    ("Tramadol", "Tramadol HCl", "Tramacet", "37.5mg/325mg", "Tablet", "Janssen"),
    ("Tramadol", "Tramadol HCl", "Trapen", "50mg", "Capsule", "Sun Pharma"),
    ("Naproxen", "Naproxen", "Naprosyn", "250mg", "Tablet", "Cipla"),
    ("Mefenamic Acid", "Mefenamic Acid", "Meftal", "500mg", "Tablet", "Blue Cross"),
    ("Mefenamic Acid", "Mefenamic Acid", "Ponstan", "250mg", "Capsule", "Pfizer"),
    ("Celecoxib", "Celecoxib", "Celebrex", "100mg", "Capsule", "Pfizer"),
    ("Celecoxib", "Celecoxib", "Colcibra", "100mg", "Capsule", "Torrent"),
    ("Etoricoxib", "Etoricoxib", "Nucoxia", "90mg", "Tablet", "Zydus Cadila"),
    ("Etoricoxib", "Etoricoxib", "Etoricoxib", "60mg", "Tablet", "Multiple"),
    
    # Antibiotics
    ("Amoxicillin", "Amoxicillin", "Mox", "500mg", "Capsule", "Sun Pharma"),
    ("Amoxicillin", "Amoxicillin", "Amoxil", "250mg", "Capsule", "GSK"),
    ("Amoxicillin + Clavulanic Acid", "Amoxicillin/Clavulanic Acid", "Augmentin", "625mg", "Tablet", "GSK"),
    ("Amoxicillin + Clavulanic Acid", "Amoxicillin/Clavulanic Acid", "Clavam", "625mg", "Tablet", "Alkem"),
    ("Amoxicillin + Clavulanic Acid", "Amoxicillin/Clavulanic Acid", "Moxclav", "625mg", "Tablet", "Sun Pharma"),
    ("Azithromycin", "Azithromycin", "Azee", "500mg", "Tablet", "Cipla"),
    ("Azithromycin", "Azithromycin", "Azithral", "500mg", "Tablet", "Alembic"),
    ("Azithromycin", "Azithromycin", "Zithrox", "500mg", "Tablet", "FDC"),
    ("Cefixime", "Cefixime", "Taxim-O", "200mg", "Tablet", "Alkem"),
    ("Cefixime", "Cefixime", "Cefix", "200mg", "Tablet", "Lupin"),
    ("Cefixime", "Cefixime", "Mahacef", "200mg", "Tablet", "Mankind"),
    ("Cefpodoxime", "Cefpodoxime Proxetil", "Cepodem", "200mg", "Tablet", "Cipla"),
    ("Cefpodoxime", "Cefpodoxime Proxetil", "Podoxi", "200mg", "Tablet", "Glenmark"),
    ("Cefuroxime", "Cefuroxime Axetil", "Ceftum", "500mg", "Tablet", "GSK"),
    ("Cefuroxime", "Cefuroxime Axetil", "Zinacef", "500mg", "Tablet", "GSK"),
    ("Ciprofloxacin", "Ciprofloxacin", "Ciplox", "500mg", "Tablet", "Cipla"),
    ("Ciprofloxacin", "Ciprofloxacin", "Cifran", "500mg", "Tablet", "Sun Pharma"),
    ("Levofloxacin", "Levofloxacin", "Levoflox", "500mg", "Tablet", "Cipla"),
    ("Levofloxacin", "Levofloxacin", "Levomac", "500mg", "Tablet", "Macleods"),
    ("Ofloxacin", "Ofloxacin", "Zanocin", "200mg", "Tablet", "Ranbaxy"),
    ("Ofloxacin", "Ofloxacin", "Oflin", "200mg", "Tablet", "Cipla"),
    ("Doxycycline", "Doxycycline", "Doxy", "100mg", "Capsule", "Multiple"),
    ("Doxycycline", "Doxycycline", "Doxicip", "100mg", "Capsule", "Cipla"),
    ("Clarithromycin", "Clarithromycin", "Claribid", "500mg", "Tablet", "Abbott"),
    ("Clarithromycin", "Clarithromycin", "Klaricid", "500mg", "Tablet", "Abbott"),
    ("Roxithromycin", "Roxithromycin", "Roxid", "150mg", "Tablet", "Cipla"),
    ("Roxithromycin", "Roxithromycin", "Roxithro", "150mg", "Tablet", "Mankind"),
    ("Metronidazole", "Metronidazole", "Flagyl", "400mg", "Tablet", "Sanofi"),
    ("Metronidazole", "Metronidazole", "Metrogyl", "400mg", "Tablet", "J.B. Chemicals"),
    ("Tinidazole", "Tinidazole", "Tiniba", "500mg", "Tablet", "Cipla"),
    ("Tinidazole", "Tinidazole", "Fasigyn", "500mg", "Tablet", "Pfizer"),
    ("Cotrimoxazole", "Trimethoprim/Sulfamethoxazole", "Septran", "480mg", "Tablet", "GSK"),
    ("Cotrimoxazole", "Trimethoprim/Sulfamethoxazole", "Ciplox-TZ", "480mg", "Tablet", "Cipla"),
    ("Linezolid", "Linezolid", "Lizolid", "600mg", "Tablet", "Glenmark"),
    ("Linezolid", "Linezolid", "Ecasil", "600mg", "Tablet", "Zydus Cadila"),
    
    # Antacids/Anti-ulcer
    ("Omeprazole", "Omeprazole", "Omez", "20mg", "Capsule", "Dr. Reddy's"),
    ("Omeprazole", "Omeprazole", "Losec", "20mg", "Capsule", "AstraZeneca"),
    ("Omeprazole", "Omeprazole", "Ocid", "20mg", "Capsule", "Cadila"),
    ("Pantoprazole", "Pantoprazole", "Pantocid", "40mg", "Tablet", "Sun Pharma"),
    ("Pantoprazole", "Pantoprazole", "Pantop", "40mg", "Tablet", "Aristo"),
    ("Pantoprazole", "Pantoprazole", "Pan", "40mg", "Tablet", "Alkem"),
    ("Rabeprazole", "Rabeprazole", "Razo", "20mg", "Tablet", "Dr. Reddy's"),
    ("Rabeprazole", "Rabeprazole", "Rabepraz", "20mg", "Tablet", "Multiple"),
    ("Esomeprazole", "Esomeprazole", "Nexium", "40mg", "Tablet", "AstraZeneca"),
    ("Esomeprazole", "Esomeprazole", "Esonac", "40mg", "Tablet", "Cipla"),
    ("Lansoprazole", "Lansoprazole", "Lanzol", "30mg", "Capsule", "Cipla"),
    ("Lansoprazole", "Lansoprazole", "Zoton", "30mg", "Capsule", "Pfizer"),
    ("Ranitidine", "Ranitidine", "Zinetac", "150mg", "Tablet", "GSK"),
    ("Ranitidine", "Ranitidine", "Rantac", "150mg", "Tablet", "J.B. Chemicals"),
    ("Famotidine", "Famotidine", "Famocid", "20mg", "Tablet", "Cipla"),
    ("Famotidine", "Famotidine", "Pepcidine", "20mg", "Tablet", "Sun Pharma"),
    ("Sucralfate", "Sucralfate", "Sucrafil", "1gm", "Tablet", "Cipla"),
    ("Sucralfate", "Sucralfate", "Ulgel", "1gm/10ml", "Suspension", "Unichem"),
    ("Magaldrate + Simethicone", "Magaldrate/Simethicone", "Rantac-D", "480mg/20mg", "Tablet", "J.B. Chemicals"),
    ("Magaldrate + Simethicone", "Magaldrate/Simethicone", "Mucaine", "480mg/20mg", "Gel", "Pfizer"),
    ("Aluminium + Magnesium Hydroxide", "Al/Mg Hydroxide", "Maalox", "400mg/400mg", "Suspension", "Sanofi"),
    ("Aluminium + Magnesium Hydroxide", "Al/Mg Hydroxide", "Digene", "400mg/400mg", "Gel", "Abbott"),
    
    # Antidiabetics
    ("Metformin", "Metformin HCl", "Glycomet", "500mg", "Tablet", "USV"),
    ("Metformin", "Metformin HCl", "Glyciphage", "500mg", "Tablet", "Franco-Indian"),
    ("Metformin", "Metformin HCl", "Formet", "500mg", "Tablet", "Sun Pharma"),
    ("Glimepiride", "Glimepiride", "Amaryl", "1mg", "Tablet", "Sanofi"),
    ("Glimepiride", "Glimepiride", "Glimy", "1mg", "Tablet", "Mankind"),
    ("Glimepiride", "Glimepiride", "Glimepiride", "2mg", "Tablet", "Multiple"),
    ("Gliclazide", "Gliclazide", "Diamicron", "80mg", "Tablet", "Servier"),
    ("Gliclazide", "Gliclazide", "Glizid", "80mg", "Tablet", "Sun Pharma"),
    ("Pioglitazone", "Pioglitazone", "Pioz", "15mg", "Tablet", "USV"),
    ("Pioglitazone", "Pioglitazone", "Pioglit", "15mg", "Tablet", "Multiple"),
    ("Sitagliptin", "Sitagliptin", "Januvia", "100mg", "Tablet", "MSD"),
    ("Sitagliptin", "Sitagliptin", "Zita", "100mg", "Tablet", "Glenmark"),
    ("Vildagliptin", "Vildagliptin", "Galvus", "50mg", "Tablet", "Novartis"),
    ("Vildagliptin", "Vildagliptin", "Vildagl", "50mg", "Tablet", "Multiple"),
    ("Empagliflozin", "Empagliflozin", "Jardiance", "10mg", "Tablet", "Boehringer"),
    ("Empagliflozin", "Empagliflozin", "Empaglif", "10mg", "Tablet", "Multiple"),
    ("Dapagliflozin", "Dapagliflozin", "Forxiga", "10mg", "Tablet", "AstraZeneca"),
    ("Dapagliflozin", "Dapagliflozin", "Dapaglif", "10mg", "Tablet", "Multiple"),
    ("Insulin Glargine", "Insulin Glargine", "Lantus", "100IU/ml", "Injection", "Sanofi"),
    ("Insulin Glargine", "Insulin Glargine", "Basalog", "100IU/ml", "Injection", "Biocon"),
    ("Insulin Human", "Human Insulin", "Huminsulin", "40IU/ml", "Injection", "Lupin"),
    ("Insulin Human", "Human Insulin", "Actrapid", "40IU/ml", "Injection", "Novo Nordisk"),
    
    # Antihypertensives
    ("Amlodipine", "Amlodipine Besylate", "Amlopres", "5mg", "Tablet", "Cipla"),
    ("Amlodipine", "Amlodipine Besylate", "Stamlo", "5mg", "Tablet", "Dr. Reddy's"),
    ("Amlodipine", "Amlodipine Besylate", "Amlokind", "5mg", "Tablet", "Mankind"),
    ("Telmisartan", "Telmisartan", "Telma", "40mg", "Tablet", "Glenmark"),
    ("Telmisartan", "Telmisartan", "Telsartan", "40mg", "Tablet", "Ipca Labs"),
    ("Telmisartan", "Telmisartan", "Telmikind", "40mg", "Tablet", "Mankind"),
    ("Losartan", "Losartan Potassium", "Losar", "50mg", "Tablet", "Torrent"),
    ("Losartan", "Losartan Potassium", "Repace", "50mg", "Tablet", "Sun Pharma"),
    ("Olmesartan", "Olmesartan Medoxomil", "Olmezest", "20mg", "Tablet", "Unichem"),
    ("Olmesartan", "Olmesartan Medoxomil", "Olmesar", "20mg", "Tablet", "Macleods"),
    ("Valsartan", "Valsartan", "Valzaar", "80mg", "Tablet", "Torrent"),
    ("Valsartan", "Valsartan", "Vasart", "80mg", "Tablet", "Cipla"),
    ("Metoprolol", "Metoprolol Succinate", "Metolar", "50mg", "Tablet", "Cipla"),
    ("Metoprolol", "Metoprolol Succinate", "Betaloc", "50mg", "Tablet", "AstraZeneca"),
    ("Metoprolol", "Metoprolol Tartrate", "Metoprolol", "25mg", "Tablet", "Multiple"),
    ("Atenolol", "Atenolol", "Aten", "50mg", "Tablet", "Zydus Cadila"),
    ("Atenolol", "Atenolol", "Tenormin", "50mg", "Tablet", "AstraZeneca"),
    ("Bisoprolol", "Bisoprolol", "Bilocor", "5mg", "Tablet", "Merck"),
    ("Bisoprolol", "Bisoprolol", "Bisoprolol", "2.5mg", "Tablet", "Multiple"),
    ("Hydrochlorothiazide", "Hydrochlorothiazide", "Hydrochlorothiazide", "12.5mg", "Tablet", "Multiple"),
    ("Chlorthalidone", "Chlorthalidone", "Hygroton", "12.5mg", "Tablet", "Multiple"),
    ("Indapamide", "Indapamide", "Natrilix", "1.5mg", "Tablet", "Servier"),
    ("Indapamide", "Indapamide", "Indapamide", "1.5mg", "Tablet", "Multiple"),
    ("Enalapril", "Enalapril Maleate", "Envas", "5mg", "Tablet", "Cadila"),
    ("Enalapril", "Enalapril Maleate", "Enalapril", "5mg", "Tablet", "Multiple"),
    ("Ramipril", "Ramipril", "Ramace", "5mg", "Tablet", "Sanofi"),
    ("Ramipril", "Ramipril", "Ramipril", "2.5mg", "Tablet", "Multiple"),
    ("Lisinopril", "Lisinopril", "Lisinopril", "5mg", "Tablet", "Multiple"),
    ("Perindopril", "Perindopril", "Coversyl", "4mg", "Tablet", "Servier"),
    ("Perindopril", "Perindopril", "Perindopril", "4mg", "Tablet", "Multiple"),
    
    # Statins/Lipid Lowering
    ("Atorvastatin", "Atorvastatin Calcium", "Atorva", "10mg", "Tablet", "Zydus Cadila"),
    ("Atorvastatin", "Atorvastatin Calcium", "Lipitor", "10mg", "Tablet", "Pfizer"),
    ("Atorvastatin", "Atorvastatin Calcium", "Tonk", "10mg", "Tablet", "Alkem"),
    ("Rosuvastatin", "Rosuvastatin Calcium", "Rosuvas", "10mg", "Tablet", "Cipla"),
    ("Rosuvastatin", "Rosuvastatin Calcium", "Crestor", "10mg", "Tablet", "AstraZeneca"),
    ("Rosuvastatin", "Rosuvastatin Calcium", "Rozavel", "10mg", "Tablet", "Sun Pharma"),
    ("Simvastatin", "Simvastatin", "Simvotin", "20mg", "Tablet", "Zydus Cadila"),
    ("Simvastatin", "Simvastatin", "Zocor", "20mg", "Tablet", "MSD"),
    ("Pravastatin", "Pravastatin", "Pravastatin", "20mg", "Tablet", "Multiple"),
    
    # Antithrombotic
    ("Clopidogrel", "Clopidogrel", "Plavix", "75mg", "Tablet", "Sanofi"),
    ("Clopidogrel", "Clopidogrel", "Clopilet", "75mg", "Tablet", "Cipla"),
    ("Clopidogrel", "Clopidogrel", "Clopidogrel", "75mg", "Tablet", "Multiple"),
    ("Aspirin + Clopidogrel", "Aspirin/Clopidogrel", "Deplatt", "75mg/75mg", "Tablet", "Torrent"),
    ("Aspirin + Clopidogrel", "Aspirin/Clopidogrel", "Clopivas", "75mg/75mg", "Tablet", "Cipla"),
    
    # Antiallergics/Antihistamines
    ("Cetirizine", "Cetirizine HCl", "Cetzine", "10mg", "Tablet", "GSK"),
    ("Cetirizine", "Cetirizine HCl", "Zyrtec", "10mg", "Tablet", "GSK"),
    ("Cetirizine", "Cetirizine HCl", "Cetrizet", "10mg", "Tablet", "Mankind"),
    ("Levocetirizine", "Levocetirizine", "Vozet", "5mg", "Tablet", "Cipla"),
    ("Levocetirizine", "Levocetirizine", "Xyzal", "5mg", "Tablet", "Sanofi"),
    ("Levocetirizine", "Levocetirizine", "Levocet", "5mg", "Tablet", "Multiple"),
    ("Fexofenadine", "Fexofenadine", "Allegra", "120mg", "Tablet", "Sanofi"),
    ("Fexofenadine", "Fexofenadine", "Fexo", "120mg", "Tablet", "Glenmark"),
    ("Fexofenadine", "Fexofenadine", "Fexofen", "120mg", "Tablet", "Multiple"),
    ("Loratadine", "Loratadine", "Claritin", "10mg", "Tablet", "Schering-Plough"),
    ("Loratadine", "Loratadine", "Lorfast", "10mg", "Tablet", "Cipla"),
    ("Desloratadine", "Desloratadine", "Deslor", "5mg", "Tablet", "Multiple"),
    ("Montelukast", "Montelukast", "Montek LC", "10mg", "Tablet", "Cipla"),
    ("Montelukast", "Montelukast", "Montair", "10mg", "Tablet", "Cipla"),
    ("Montelukast + Levocetirizine", "Montelukast/Levocetirizine", "Montek LC", "10mg/5mg", "Tablet", "Cipla"),
    ("Montelukast + Levocetirizine", "Montelukast/Levocetirizine", "Montek", "10mg/5mg", "Tablet", "Cipla"),
    ("Pheniramine", "Pheniramine Maleate", "Avil", "25mg", "Tablet", "Sanofi"),
    ("Pheniramine", "Pheniramine Maleate", "Avil", "22.75mg/ml", "Injection", "Sanofi"),
    ("Chlorpheniramine", "Chlorpheniramine Maleate", "Piriton", "4mg", "Tablet", "GSK"),
    ("Chlorpheniramine", "Chlorpheniramine Maleate", "Chlorpheniramine", "4mg", "Tablet", "Multiple"),
    ("Diphenhydramine", "Diphenhydramine", "Benadryl", "25mg", "Capsule", "J&J"),
    ("Diphenhydramine", "Diphenhydramine", "Diphenhydramine", "50mg/ml", "Injection", "Multiple"),
    
    # Cough/Cold
    ("Dextromethorphan", "Dextromethorphan HBr", "Corex", "15mg/5ml", "Syrup", "Pfizer"),
    ("Dextromethorphan", "Dextromethorphan HBr", "Benadryl DR", "15mg/5ml", "Syrup", "J&J"),
    ("Ambroxol", "Ambroxol HCl", "Ambroxol", "30mg", "Tablet", "Multiple"),
    ("Ambroxol", "Ambroxol HCl", "Mucolite", "30mg", "Tablet", "Boehringer"),
    ("Ambroxol + Levosalbutamol", "Ambroxol/Levosalbutamol", "Ambroxol-LS", "30mg/1mg", "Tablet", "Multiple"),
    ("Bromhexine", "Bromhexine HCl", "Bisolvon", "8mg", "Tablet", "Boehringer"),
    ("Bromhexine", "Bromhexine HCl", "Bromhexine", "8mg", "Tablet", "Multiple"),
    ("Guaifenesin", "Guaifenesin", "Chericof", "100mg/5ml", "Syrup", "Cipla"),
    ("Guaifenesin", "Guaifenesin", "Grilinctus", "100mg/5ml", "Syrup", "Franco-Indian"),
    ("Codeine Phosphate", "Codeine Phosphate", "Codeine", "10mg/5ml", "Syrup", "Multiple"),
    ("Promethazine", "Promethazine HCl", "Phenergan", "25mg", "Tablet", "Sanofi"),
    ("Promethazine", "Promethazine HCl", "Promethazine", "25mg", "Tablet", "Multiple"),
    
    # Antiemetics
    ("Ondansetron", "Ondansetron", "Emeset", "4mg", "Tablet", "Cipla"),
    ("Ondansetron", "Ondansetron", "Zofran", "4mg", "Tablet", "GSK"),
    ("Ondansetron", "Ondansetron", "Ondem", "4mg", "Tablet", "Alkem"),
    ("Domperidone", "Domperidone", "Domstal", "10mg", "Tablet", "Torrent"),
    ("Domperidone", "Domperidone", "Motilium", "10mg", "Tablet", "Janssen"),
    ("Metoclopramide", "Metoclopramide", "Perinorm", "10mg", "Tablet", "Ipca Labs"),
    ("Metoclopramide", "Metoclopramide", "Metoclopramide", "10mg", "Tablet", "Multiple"),
    
    # Laxatives
    ("Bisacodyl", "Bisacodyl", "Dulcolax", "5mg", "Tablet", "Boehringer"),
    ("Bisacodyl", "Bisacodyl", "Bisacodyl", "5mg", "Tablet", "Multiple"),
    ("Sodium Picosulfate", "Sodium Picosulfate", "Cremalax", "5mg/5ml", "Syrup", "Multiple"),
    ("Lactulose", "Lactulose", "Duphalac", "10gm/15ml", "Syrup", "Abbott"),
    ("Lactulose", "Lactulose", "Lactulose", "10gm/15ml", "Syrup", "Multiple"),
    ("Isabgol", "Psyllium Husk", "Isabgol", "3.5gm", "Powder", "Multiple"),
    ("Polyethylene Glycol", "PEG 3350", "Movicol", "13.125gm", "Sachet", "Norgine"),
    
    # Antispasmodics
    ("Dicyclomine", "Dicyclomine HCl", "Meftal Spas", "20mg/500mg", "Tablet", "Blue Cross"),
    ("Dicyclomine", "Dicyclomine HCl", "Spasmo-Proxyvon", "20mg/50mg", "Tablet", "Multiple"),
    ("Drotaverine", "Drotaverine HCl", "Drotin", "80mg", "Tablet", "Walter Bushnell"),
    ("Drotaverine", "Drotaverine HCl", "Drotaverine", "80mg", "Tablet", "Multiple"),
    ("Mebeverine", "Mebeverine HCl", "Colospa", "135mg", "Tablet", "Abbott"),
    ("Mebeverine", "Mebeverine HCl", "Mebeverine", "135mg", "Tablet", "Multiple"),
    ("Hyoscine Butylbromide", "Hyoscine Butylbromide", "Buscopan", "10mg", "Tablet", "Boehringer"),
    ("Hyoscine Butylbromide", "Hyoscine Butylbromide", "Hyoscine", "10mg", "Tablet", "Multiple"),
    
    # Vitamins/Supplements
    ("Vitamin D3", "Cholecalciferol", "Calcirol", "60000 IU", "Sachet", "Cipla"),
    ("Vitamin D3", "Cholecalciferol", "D-Rise", "60000 IU", "Sachet", "USV"),
    ("Vitamin D3", "Cholecalciferol", "Uprise D3", "60000 IU", "Capsule", "Mankind"),
    ("Vitamin B12", "Methylcobalamin", "Nurokind", "1500mcg", "Tablet", "Mankind"),
    ("Vitamin B12", "Methylcobalamin", "Mecobalamin", "1500mcg", "Tablet", "Multiple"),
    ("Vitamin B12", "Cyanocobalamin", "Vitcofol", "500mcg", "Tablet", "FDC"),
    ("Folic Acid", "Folic Acid", "Folinic", "5mg", "Tablet", "Multiple"),
    ("Folic Acid", "Folic Acid", "Folvite", "5mg", "Tablet", "Pfizer"),
    ("Multivitamin", "Multivitamin", "A to Z", "NS", "Tablet", "Alkem"),
    ("Multivitamin", "Multivitamin", "Becosules", "NS", "Capsule", "Pfizer"),
    ("Multivitamin", "Multivitamin", "Supradyn", "NS", "Tablet", "Bayer"),
    ("Multivitamin", "Multivitamin", "Revital", "NS", "Capsule", "Ranbaxy"),
    ("Calcium + Vitamin D3", "Calcium Carbonate/Vit D3", "Shelcal", "500mg/250IU", "Tablet", "Torrent"),
    ("Calcium + Vitamin D3", "Calcium Carbonate/Vit D3", "Calcirol", "500mg/250IU", "Tablet", "Cipla"),
    ("Calcium + Vitamin D3", "Calcium Citrate/Vit D3", "Osteocal", "250mg/200IU", "Tablet", "Multiple"),
    ("Iron + Folic Acid", "Ferrous Sulfate/Folic Acid", "Ferium", "100mg/0.5mg", "Tablet", "Emcure"),
    ("Iron + Folic Acid", "Ferrous Fumarate/Folic Acid", "Orofer", "100mg/0.5mg", "Tablet", "Emcure"),
    ("Zinc", "Zinc Sulfate", "Zincovit", "22.5mg", "Tablet", "Apex Labs"),
    ("Zinc", "Zinc Acetate", "Zincovit", "20mg", "Syrup", "Apex Labs"),
    
    # Thyroid
    ("Thyroxine Sodium", "Levothyroxine", "Eltroxin", "50mcg", "Tablet", "GSK"),
    ("Thyroxine Sodium", "Levothyroxine", "Thyronorm", "50mcg", "Tablet", "Abbott"),
    ("Thyroxine Sodium", "Levothyroxine", "Thyrox", "50mcg", "Tablet", "Multiple"),
    ("Carbimazole", "Carbimazole", "Neomercazole", "5mg", "Tablet", "RPG Life Sciences"),
    ("Carbimazole", "Carbimazole", "Carbimazole", "5mg", "Tablet", "Multiple"),
    
    # Corticosteroids
    ("Prednisolone", "Prednisolone", "Wysolone", "5mg", "Tablet", "Pfizer"),
    ("Prednisolone", "Prednisolone", "Prednisolone", "10mg", "Tablet", "Multiple"),
    ("Dexamethasone", "Dexamethasone", "Decdan", "0.5mg", "Tablet", "Zydus Cadila"),
    ("Dexamethasone", "Dexamethasone", "Dexamethasone", "0.5mg", "Tablet", "Multiple"),
    ("Methylprednisolone", "Methylprednisolone", "Medrol", "4mg", "Tablet", "Pfizer"),
    ("Methylprednisolone", "Methylprednisolone", "Methylpred", "4mg", "Tablet", "Multiple"),
    ("Hydrocortisone", "Hydrocortisone", "Cortiject", "100mg", "Injection", "Multiple"),
    
    # Antifungals
    ("Fluconazole", "Fluconazole", "Fluka", "150mg", "Tablet", "Cipla"),
    ("Fluconazole", "Fluconazole", "Diflucan", "150mg", "Capsule", "Pfizer"),
    ("Fluconazole", "Fluconazole", "Zocon", "150mg", "Tablet", "FDC"),
    ("Itraconazole", "Itraconazole", "Itaspor", "100mg", "Capsule", "Janssen"),
    ("Itraconazole", "Itraconazole", "Itraconazole", "100mg", "Capsule", "Multiple"),
    ("Terbinafine", "Terbinafine", "Lamisil", "250mg", "Tablet", "Novartis"),
    ("Terbinafine", "Terbinafine", "Terbinaforce", "250mg", "Tablet", "Cipla"),
    ("Clotrimazole", "Clotrimazole", "Candid", "1%", "Cream", "Glenmark"),
    ("Clotrimazole", "Clotrimazole", "Clotrimazole", "1%", "Cream", "Multiple"),
    ("Ketoconazole", "Ketoconazole", "Nizral", "200mg", "Tablet", "Janssen"),
    ("Ketoconazole", "Ketoconazole", "Ketoconazole", "2%", "Shampoo", "Multiple"),
    
    # Antivirals
    ("Acyclovir", "Acyclovir", "Zovirax", "400mg", "Tablet", "GSK"),
    ("Acyclovir", "Acyclovir", "Acyclovir", "400mg", "Tablet", "Multiple"),
    ("Valacyclovir", "Valacyclovir", "Valcivir", "500mg", "Tablet", "Cipla"),
    ("Valacyclovir", "Valacyclovir", "Valtrex", "500mg", "Tablet", "GSK"),
    ("Oseltamivir", "Oseltamivir", "Tamiflu", "75mg", "Capsule", "Roche"),
    ("Oseltamivir", "Oseltamivir", "Oseltamivir", "75mg", "Capsule", "Multiple"),
    
    # Antimalarials
    ("Chloroquine", "Chloroquine Phosphate", "Lariago", "250mg", "Tablet", "Ipca Labs"),
    ("Chloroquine", "Chloroquine Phosphate", "Chloroquine", "250mg", "Tablet", "Multiple"),
    ("Artemether + Lumefantrine", "Artemether/Lumefantrine", "Lonart", "80mg/480mg", "Tablet", "Novartis"),
    ("Artemether + Lumefantrine", "Artemether/Lumefantrine", "Artemether-Lumefantrine", "80mg/480mg", "Tablet", "Multiple"),
    
    # Antitubercular
    ("Isoniazid", "Isoniazid", "Isoniazid", "100mg", "Tablet", "Multiple"),
    ("Rifampicin", "Rifampicin", "Rifampicin", "450mg", "Capsule", "Multiple"),
    ("Ethambutol", "Ethambutol", "Ethambutol", "800mg", "Tablet", "Multiple"),
    ("Pyrazinamide", "Pyrazinamide", "Pyrazinamide", "750mg", "Tablet", "Multiple"),
    ("AKT-4 Kit", "HRZE", "AKT-4", "Kit", "Kit", "Lupin"),
    
    # Antiepileptics
    ("Phenytoin", "Phenytoin Sodium", "Eptoin", "100mg", "Tablet", "Abbott"),
    ("Phenytoin", "Phenytoin Sodium", "Phenytoin", "100mg", "Tablet", "Multiple"),
    ("Carbamazepine", "Carbamazepine", "Tegretol", "200mg", "Tablet", "Novartis"),
    ("Carbamazepine", "Carbamazepine", "Carbamazepine", "200mg", "Tablet", "Multiple"),
    ("Valproic Acid", "Sodium Valproate", "Valparin", "200mg", "Tablet", "Abbott"),
    ("Valproic Acid", "Sodium Valproate", "Valproate", "200mg", "Tablet", "Multiple"),
    ("Levetiracetam", "Levetiracetam", "Levera", "500mg", "Tablet", "Intas"),
    ("Levetiracetam", "Levetiracetam", "Keppra", "500mg", "Tablet", "UCB"),
    ("Lamotrigine", "Lamotrigine", "Lamictal", "50mg", "Tablet", "GSK"),
    ("Lamotrigine", "Lamotrigine", "Lamotrigine", "50mg", "Tablet", "Multiple"),
    
    # Antidepressants
    ("Sertraline", "Sertraline HCl", "Zoloft", "50mg", "Tablet", "Pfizer"),
    ("Sertraline", "Sertraline HCl", "Sertraline", "50mg", "Tablet", "Multiple"),
    ("Fluoxetine", "Fluoxetine HCl", "Prodep", "20mg", "Capsule", "Sun Pharma"),
    ("Fluoxetine", "Fluoxetine HCl", "Fludac", "20mg", "Capsule", "Cadila"),
    ("Escitalopram", "Escitalopram Oxalate", "Nexito", "10mg", "Tablet", "Cipla"),
    ("Escitalopram", "Escitalopram Oxalate", "Escitalopram", "10mg", "Tablet", "Multiple"),
    ("Paroxetine", "Paroxetine HCl", "Paxil", "20mg", "Tablet", "GSK"),
    ("Paroxetine", "Paroxetine HCl", "Paroxetine", "20mg", "Tablet", "Multiple"),
    
    # Anxiolytics/Sedatives
    ("Alprazolam", "Alprazolam", "Alprax", "0.5mg", "Tablet", "Torrent"),
    ("Alprazolam", "Alprazolam", "Restyl", "0.5mg", "Tablet", "Cipla"),
    ("Clonazepam", "Clonazepam", "Rivotril", "0.5mg", "Tablet", "Roche"),
    ("Clonazepam", "Clonazepam", "Clonotril", "0.5mg", "Tablet", "Intas"),
    ("Lorazepam", "Lorazepam", "Ativan", "1mg", "Tablet", "Wyeth"),
    ("Lorazepam", "Lorazepam", "Lorazepam", "1mg", "Tablet", "Multiple"),
    ("Diazepam", "Diazepam", "Calmpose", "5mg", "Tablet", "Ranbaxy"),
    ("Diazepam", "Diazepam", "Valium", "5mg", "Tablet", "Roche"),
    
    # Antipsychotics
    ("Risperidone", "Risperidone", "Risdone", "2mg", "Tablet", "Intas"),
    ("Risperidone", "Risperidone", "Risperdal", "2mg", "Tablet", "Janssen"),
    ("Olanzapine", "Olanzapine", "Oleanz", "5mg", "Tablet", "Sun Pharma"),
    ("Olanzapine", "Olanzapine", "Zyprexa", "5mg", "Tablet", "Lilly"),
    ("Quetiapine", "Quetiapine", "Qutipin", "100mg", "Tablet", "Intas"),
    ("Quetiapine", "Quetiapine", "Seroquel", "100mg", "Tablet", "AstraZeneca"),
    
    # COPD/Asthma Inhalers
    ("Salbutamol", "Salbutamol", "Asthalin", "100mcg", "Inhaler", "Cipla"),
    ("Salbutamol", "Salbutamol", "Ventolin", "100mcg", "Inhaler", "GSK"),
    ("Salbutamol", "Salbutamol", "Salbutamol", "2mg/5ml", "Syrup", "Multiple"),
    ("Formoterol + Budesonide", "Formoterol/Budesonide", "Foracort", "6mcg/200mcg", "Inhaler", "Cipla"),
    ("Formoterol + Budesonide", "Formoterol/Budesonide", "Symbicort", "6mcg/200mcg", "Inhaler", "AstraZeneca"),
    ("Salmeterol + Fluticasone", "Salmeterol/Fluticasone", "Seroflo", "25mcg/250mcg", "Inhaler", "Cipla"),
    ("Salmeterol + Fluticasone", "Salmeterol/Fluticasone", "Seretide", "25mcg/250mcg", "Inhaler", "GSK"),
    ("Tiotropium", "Tiotropium Bromide", "Spiriva", "18mcg", "Inhaler", "Boehringer"),
    ("Tiotropium", "Tiotropium Bromide", "Tiova", "18mcg", "Inhaler", "Cipla"),
    ("Budesonide", "Budesonide", "Budecort", "200mcg", "Inhaler", "Cipla"),
    ("Budesonide", "Budesonide", "Pulmicort", "200mcg", "Inhaler", "AstraZeneca"),
    
    # Nasal Sprays
    ("Fluticasone Nasal", "Fluticasone Propionate", "Flonase", "50mcg", "Nasal Spray", "GSK"),
    ("Fluticasone Nasal", "Fluticasone Propionate", "Fluticasone", "50mcg", "Nasal Spray", "Multiple"),
    ("Mometasone Nasal", "Mometasone Furoate", "Nasonex", "50mcg", "Nasal Spray", "MSD"),
    ("Mometasone Nasal", "Mometasone Furoate", "Mometasone", "50mcg", "Nasal Spray", "Multiple"),
    ("Xylometazoline", "Xylometazoline HCl", "Otrivin", "0.1%", "Nasal Drops", "Novartis"),
    ("Xylometazoline", "Xylometazoline HCl", "Nasivion", "0.1%", "Nasal Drops", "Merck"),
    
    # Eye Drops
    ("Ciprofloxacin Eye Drops", "Ciprofloxacin", "Ciplox", "0.3%", "Eye Drops", "Cipla"),
    ("Ciprofloxacin Eye Drops", "Ciprofloxacin", "Cifran", "0.3%", "Eye Drops", "Sun Pharma"),
    ("Moxifloxacin Eye Drops", "Moxifloxacin", "Moxiflox", "0.5%", "Eye Drops", "Cipla"),
    ("Moxifloxacin Eye Drops", "Moxifloxacin", "Vigamox", "0.5%", "Eye Drops", "Alcon"),
    ("Timolol Eye Drops", "Timolol Maleate", "Timolol", "0.5%", "Eye Drops", "Multiple"),
    ("Latanoprost Eye Drops", "Latanoprost", "Xalatan", "0.005%", "Eye Drops", "Pfizer"),
    ("Latanoprost Eye Drops", "Latanoprost", "Latanoprost", "0.005%", "Eye Drops", "Multiple"),
    ("Carboxymethylcellulose", "CMC", "Refresh Tears", "0.5%", "Eye Drops", "Allergan"),
    ("Carboxymethylcellulose", "CMC", "Tearplus", "0.5%", "Eye Drops", "Sun Pharma"),
    
    # Contraceptives
    ("Levonorgestrel + Ethinylestradiol", "Levonorgestrel/Ethinylestradiol", "Novelon", "0.15mg/0.03mg", "Tablet", "Piramal"),
    ("Levonorgestrel + Ethinylestradiol", "Levonorgestrel/Ethinylestradiol", "Yasmin", "3mg/0.03mg", "Tablet", "Bayer"),
    ("Desogestrel + Ethinylestradiol", "Desogestrel/Ethinylestradiol", "Marvelon", "0.15mg/0.03mg", "Tablet", "MSD"),
    ("Levonorgestrel (Emergency)", "Levonorgestrel", "i-Pill", "1.5mg", "Tablet", "Piramal"),
    ("Levonorgestrel (Emergency)", "Levonorgestrel", "Unwanted 72", "1.5mg", "Tablet", "Mankind"),
    
    # Urinary
    ("Tamsulosin", "Tamsulosin HCl", "Tamsulosin", "0.4mg", "Tablet", "Multiple"),
    ("Tamsulosin", "Tamsulosin HCl", "Veltam", "0.4mg", "Tablet", "Intas"),
    ("Dutasteride", "Dutasteride", "Dutas", "0.5mg", "Capsule", "Dr. Reddy's"),
    ("Dutasteride", "Dutasteride", "Avodart", "0.5mg", "Capsule", "GSK"),
    ("Finasteride", "Finasteride", "Finax", "1mg", "Tablet", "Dr. Reddy's"),
    ("Finasteride", "Finasteride", "Propecia", "1mg", "Tablet", "MSD"),
    ("Silodosin", "Silodosin", "Silodal", "8mg", "Capsule", "Sun Pharma"),
    ("Silodosin", "Silodosin", "Rapaflo", "8mg", "Capsule", "Multiple"),
    
    # Erectile Dysfunction
    ("Sildenafil", "Sildenafil Citrate", "Viagra", "50mg", "Tablet", "Pfizer"),
    ("Sildenafil", "Sildenafil Citrate", "Sildenafil", "50mg", "Tablet", "Multiple"),
    ("Tadalafil", "Tadalafil", "Cialis", "10mg", "Tablet", "Lilly"),
    ("Tadalafil", "Tadalafil", "Tadalafil", "10mg", "Tablet", "Multiple"),
    ("Vardenafil", "Vardenafil", "Levitra", "10mg", "Tablet", "Bayer"),
    ("Vardenafil", "Vardenafil", "Vardenafil", "10mg", "Tablet", "Multiple"),
]

# Insert all medicines
for med in medicines:
    c.execute('''
        INSERT INTO medicine_reference (name, generic_name, brand, strength, dosage_form, manufacturer)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', med)

conn.commit()

# Verify count
count = c.execute('SELECT COUNT(*) FROM medicine_reference').fetchone()[0]
print(f"Inserted {count} medicine reference records")

# Show sample
samples = c.execute('SELECT * FROM medicine_reference LIMIT 10').fetchall()
for s in samples:
    print(dict(s))

conn.close()