"""Comprehensive database seeder for LegalLens PK (Roles, Users, 8 Pakistani Acts, 210 Eval Questions)."""
from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from app.ai.ingestion.pipeline import rebuild_all_search_indexes
from app.extensions import db
from app.models.administration import (
    AuditLog,
    EvaluationQuestion,
    IngestionLog,
    SystemSetting,
)
from app.models.ai_retrieval import LegalChunk, SourceReference
from app.models.authentication import Permission, Role, User, UserRole
from app.models.legal_documents import (
    DocumentVersion,
    LegalAct,
    LegalChapter,
    LegalSection,
    LegalSubsection,
)
from app.models.legal_taxonomy import (
    ActCategory,
    Jurisdiction,
    LegalCategory,
    LegalCollection,
    LegalKeyword,
)
from app.models.research import Bookmark, ResearchFolder, ResearchNote, SavedResearch

ROLES_SPEC = [
    ("public_visitor", "Public Visitor", "Browse public Pakistani Acts and statutory library."),
    ("student_researcher", "Student / Researcher", "Access AI Legal Chat, Workspace, Notes, Bookmarks, and PDF Q&A."),
    ("reviewer", "Legal Reviewer", "Review AI responses, feedback, and AI evaluation benchmarks."),
    ("administrator", "Administrator", "Full corpus, user, role, index, evaluation, and system settings management."),
]

PERMISSIONS_SPEC = [
    ("legal.read", "View Public Legal Library", "legal"),
    ("chat.ask", "Use AI Legal Research Chat", "chatbot"),
    ("research.manage", "Manage Research Folders, Notes & Bookmarks", "research"),
    ("documents.upload", "Upload and Analyze Private PDFs", "documents"),
    ("evaluation.review", "Review Benchmark Questions & Results", "evaluation"),
    ("admin.corpus", "Manage Legal Acts, Sections & Ingestion", "admin"),
    ("admin.users", "Manage Users, Roles & System Settings", "admin"),
]

JURISDICTIONS_SPEC = [
    ("Federal (Pakistan)", "PK-FED", "federal", "Federal legislation enacted by the Parliament of Pakistan or applicable nationwide."),
    ("Punjab", "PK-PB", "provincial", "Provincial legislation enacted by the Provincial Assembly of the Punjab."),
    ("Sindh", "PK-SD", "provincial", "Provincial legislation enacted by the Provincial Assembly of Sindh."),
    ("Khyber Pakhtunkhwa", "PK-KP", "provincial", "Provincial legislation enacted by the Provincial Assembly of Khyber Pakhtunkhwa."),
    ("Balochistan", "PK-BA", "provincial", "Provincial legislation enacted by the Provincial Assembly of Balochistan."),
    ("Islamabad Capital Territory", "PK-ICT", "capital_territory", "Legislation specific to Islamabad Capital Territory."),
]

CATEGORIES_SPEC = [
    ("Constitutional Law", "constitutional-law", "Fundamental rights, writ jurisdiction, and constitutional structure.", "bi-bank", 1),
    ("Cybercrime & Digital Law", "cybercrime-digital", "Electronic crimes, online fraud, cyber stalking, and data protection.", "bi-shield-lock", 2),
    ("Criminal Law", "criminal-law", "Penal offences, punishments, theft, fraud, and intimidation.", "bi-exclamation-octagon", 3),
    ("Criminal Procedure", "criminal-procedure", "FIR registration, arrest powers, remand, and bail procedures.", "bi-journal-check", 4),
    ("Civil Procedure", "civil-procedure", "Civil suits, res judicata, appeals, revisions, and injunctions.", "bi-briefcase", 5),
    ("Family Law", "family-law", "Nikah registration, talaq, khula, polygamy, and maintenance.", "bi-people", 6),
    ("Consumer Protection", "consumer-protection", "Defective goods, faulty services, and consumer court claims.", "bi-cart-check", 7),
    ("Employment & Labour Law", "employment-labour", "Wage periods, timely payment, deductions, and worker claims.", "bi-person-workspace", 8),
]

KEYWORDS_SPEC = [
    ("online fraud", "en", "electronic fraud peca section 14", "Cybercrime & Digital Law"),
    ("cyber stalking", "en", "cyber stalking harassment peca section 24", "Cybercrime & Digital Law"),
    ("fundamental rights", "en", "constitution fundamental rights article 9 19 25", "Constitutional Law"),
    ("bail", "en", "bail non-bailable pre-arrest crpc 497 498", "Criminal Procedure"),
    ("FIR", "en", "first information report cognizable offence crpc 154", "Criminal Procedure"),
    ("cheating", "en", "cheating dishonestly inducing delivery property ppc 420", "Criminal Law"),
    ("theft", "en", "theft movable property ppc 378 379", "Criminal Law"),
    ("injunction", "en", "temporary injunction stay order cpc order 39", "Civil Procedure"),
    ("talaq", "en", "divorce talaq notice reconciliation mflo section 7", "Family Law"),
    ("defective product", "en", "defective product consumer court punjab section 4", "Consumer Protection"),
    ("unpaid wages", "en", "delayed wages deductions payment of wages act", "Employment & Labour Law"),
    ("online dhoka", "roman_ur", "electronic fraud peca section 14 cheating", "Cybercrime & Digital Law"),
    ("zamanat", "roman_ur", "bail non-bailable pre-arrest crpc 497 498", "Criminal Procedure"),
    ("chori ki saza", "roman_ur", "theft punishment ppc section 378 379", "Criminal Law"),
    ("talaq ka qanoon", "roman_ur", "divorce talaq procedure notice mflo section 7", "Family Law"),
    ("mulazim ki tankhwah", "roman_ur", "employee wages payment act section 5 15", "Employment & Labour Law"),
    ("آن لائن دھوکہ", "ur", "electronic fraud peca section 14", "Cybercrime & Digital Law"),
    ("ضمانت", "ur", "bail crpc 497 498", "Criminal Procedure"),
    ("بنیادی حقوق", "ur", "fundamental rights constitution pakistan", "Constitutional Law"),
    ("طلاق کا طریقہ", "ur", "talaq notice 90 days mflo section 7", "Family Law"),
]

# Authentic, verified Pakistani statutory corpus (8 Acts across Federal & Provincial Punjab)
CORPUS_ACTS = [
    {
        "title": "The Constitution of the Islamic Republic of Pakistan, 1973",
        "short_title": "Constitution of Pakistan 1973",
        "act_number": "Constitution of 1973",
        "year": 1973,
        "jurisdiction_code": "PK-FED",
        "category_slug": "constitutional-law",
        "language": "en",
        "source_url": "https://na.gov.pk/uploads/documents/1333523681_951.pdf",
        "source_type": "parliament_pk",
        "version_identifier": "CONST-1973-26TH-AMD",
        "effective_date": date(1973, 8, 14),
        "amendment_status": "Verified constitutional baseline",
        "summary": "Supreme law of Pakistan establishing fundamental rights, separation of powers, federal structure, and writ jurisdiction of High Courts.",
        "is_featured": True,
        "chapters": [
            {
                "chapter_number": "Part I & II",
                "title": "Introductory & Fundamental Rights",
                "sections": [
                    {
                        "section_number": "4",
                        "title": "Right of individuals to be dealt with in accordance with law, etc.",
                        "full_text": "Article 4(1): To enjoy the protection of law and to be treated in accordance with law is the inalienable right of every citizen, wherever he may be, and of every other person for the time being within Pakistan. (2) In particular: (a) no action detrimental to the life, liberty, body, reputation or property of any person shall be taken except in accordance with law; (b) no person shall be prevented from or be hindered in doing that which is not prohibited by law; and (c) no person shall be compelled to do that which the law does not require him to do.",
                        "plain_english_summary": "Guarantees rule of law: no authority can harm a person's life, liberty, reputation, or property without lawful backing.",
                        "urdu_summary": "ہر شہری کو قانون کے مطابق تحفظ اور سلوک کا ناقابلِ تنسیخ حق حاصل ہے۔ قانون کے بغیر کسی کی جان، آزادی یا جائیداد کو نقصان نہیں پہنچایا جا سکتا۔",
                        "penalty_summary": "Constitutional guarantee enforceable via High Court writ",
                        "subsections": [
                            ("(1)", "Protection of law is an inalienable right of every citizen and person within Pakistan."),
                            ("(2)(a)", "No detrimental action against life, liberty, body, reputation, or property except per law."),
                        ],
                    },
                    {
                        "section_number": "9",
                        "title": "Security of person",
                        "full_text": "Article 9: No person shall be deprived of life or liberty save in accordance with law.",
                        "plain_english_summary": "Protects every individual's right to life and personal liberty unless restricted by valid due-process law.",
                        "urdu_summary": "قانون کے مطابق عمل کے بغیر کسی شخص کو زندگی یا ذاتی آزادی سے محروم نہیں کیا جا سکتا۔",
                        "penalty_summary": "Fundamental Right",
                        "subsections": [],
                    },
                    {
                        "section_number": "10A",
                        "title": "Right to fair trial",
                        "full_text": "Article 10A: For the determination of his civil rights and obligations or in any criminal charge against him a person shall be entitled to a fair trial and due process.",
                        "plain_english_summary": "Entitles every person in civil disputes or criminal prosecutions to a fair trial and due process of law.",
                        "urdu_summary": "دیوانی حقوق یا فوجداری الزام کے فیصلے میں ہر شخص کو منصفانہ سماعت (Fair Trial) اور قانونی عمل کا حق حاصل ہے۔",
                        "penalty_summary": "Fundamental Right (18th Amendment)",
                        "subsections": [],
                    },
                    {
                        "section_number": "14",
                        "title": "Inviolability of dignity of man, etc.",
                        "full_text": "Article 14(1): The dignity of man and, subject to law, the privacy of home, shall be inviolable. (2) No person shall be subjected to torture for the purpose of extracting evidence.",
                        "plain_english_summary": "Protects human dignity and privacy of the home, and strictly prohibits torture to extract evidence.",
                        "urdu_summary": "انسان کی عزت و وقار اور گھر کی رازداری ناقابلِ خلاف ورزی ہے، اور شہادت لینے کے لیے تشدد ممنوع ہے۔",
                        "penalty_summary": "Fundamental Right prohibiting torture",
                        "subsections": [],
                    },
                    {
                        "section_number": "19",
                        "title": "Freedom of speech, etc.",
                        "full_text": "Article 19: Every citizen shall have the right to freedom of speech and expression, and there shall be freedom of the press, subject to any reasonable restrictions imposed by law in the interest of the glory of Islam or the integrity, security or defence of Pakistan or any part thereof, friendly relations with foreign States, public order, decency or morality, or in relation to contempt of court, commission of or incitement to an offence.",
                        "plain_english_summary": "Grants citizens freedom of speech, expression, and press subject to reasonable statutory restrictions.",
                        "urdu_summary": "ہر شہری کو اظہارِ رائے اور پریس کی آزادی حاصل ہے جو قانون کے تحت معقول پابندیوں سے مشروط ہے۔",
                        "penalty_summary": "Qualified Fundamental Right",
                        "subsections": [],
                    },
                    {
                        "section_number": "19A",
                        "title": "Right to information",
                        "full_text": "Article 19A: Every citizen shall have the right to have access to information in all matters of public importance subject to regulation and reasonable restrictions imposed by law.",
                        "plain_english_summary": "Gives citizens the constitutional right to access public-importance information held by state bodies.",
                        "urdu_summary": "عوام کے مفاد کے تمام معاملات میں ہر شہری کو معلومات تک رسائی کا حق حاصل ہے۔",
                        "penalty_summary": "Fundamental Right",
                        "subsections": [],
                    },
                    {
                        "section_number": "25",
                        "title": "Equality of citizens",
                        "full_text": "Article 25(1): All citizens are equal before law and are entitled to equal protection of law. (2) There shall be no discrimination on the basis of sex. (3) Nothing in this Article shall prevent the State from making any special provision for the protection of women and children.",
                        "plain_english_summary": "Establishes equality before law, prohibits sex-based discrimination, and allows protective measures for women and children.",
                        "urdu_summary": "تمام شہری قانون کی نظر میں برابر ہیں اور جنس کی بنیاد پر کوئی امتیاز نہیں برتا جائے گا۔",
                        "penalty_summary": "Fundamental Right",
                        "subsections": [],
                    },
                ],
            },
            {
                "chapter_number": "Part VII",
                "title": "The Judicature — High Court Writ Jurisdiction",
                "sections": [
                    {
                        "section_number": "199",
                        "title": "Jurisdiction of High Court (Writ Petition)",
                        "full_text": "Article 199(1): Subject to the Constitution, a High Court may, if it is satisfied that no other adequate remedy is provided by law, on the application of any aggrieved party, make an order directing a person performing functions in connection with the affairs of the Federation, a Province or a local authority to refrain from doing anything he is not permitted by law to do, or to do anything he is required by law to do; or declaring that any act done or proceeding taken is without lawful authority and is of no legal effect.",
                        "plain_english_summary": "Empowers High Courts to issue writs against unlawful government actions or enforce fundamental rights when no other adequate remedy exists.",
                        "urdu_summary": "ہائی کورٹ متاثرہ شہری کی درخواست پر سرکاری اداروں کے غیر قانونی اقدامات کو کالعدم قرار دینے اور بنیادی حقوق کے نفاذ کا حکم دے سکتی ہے۔",
                        "penalty_summary": "Constitutional Writ Remedy",
                        "subsections": [],
                    }
                ],
            },
        ],
    },
    {
        "title": "Prevention of Electronic Crimes Act, 2016",
        "short_title": "PECA 2016",
        "act_number": "Act No. XL of 2016",
        "year": 2016,
        "jurisdiction_code": "PK-FED",
        "category_slug": "cybercrime-digital",
        "language": "en",
        "source_url": "https://pakistancode.gov.pk/english/UY2FqaJw1-apaUY2Fqa-apaUY2Npa5po-sg-jjjjjjjjjjjjj",
        "source_type": "molj_pk",
        "version_identifier": "PECA-2016-V1",
        "effective_date": date(2016, 8, 19),
        "amendment_status": "Federal Act (with statutory references)",
        "summary": "Pakistan's primary federal cybercrime statute governing unauthorized access, electronic fraud, identity theft, online dignity offences, cyber harassment, and cyber stalking.",
        "is_featured": True,
        "chapters": [
            {
                "chapter_number": "Chapter II",
                "title": "Offences and Punishments",
                "sections": [
                    {
                        "section_number": "3",
                        "title": "Unauthorized access to information system or data",
                        "full_text": "Section 3: Whoever with dishonest intention gains unauthorized access to any information system or data shall be punished with imprisonment for a term which may extend to three months or with fine which may extend to fifty thousand rupees or with both.",
                        "plain_english_summary": "Criminalizes hacking or gaining unauthorized access to a computer, mobile phone, or data with dishonest intent.",
                        "urdu_summary": "بدنیتی سے کسی کے کمپیوٹر، سسٹم یا ڈیٹا تک غیر مجاز رسائی پر تین ماہ تک قید یا پچاس ہزار روپے تک جرمانہ یا دونوں سزائیں ہو سکتی ہیں۔",
                        "penalty_summary": "Up to 3 months imprisonment and/or Rs. 50,000 fine",
                        "subsections": [],
                    },
                    {
                        "section_number": "4",
                        "title": "Unauthorized copying or transmission of data",
                        "full_text": "Section 4: Whoever with dishonest intention and without authorization copies or otherwise transmits or causes to be transmitted any data shall be punished with imprisonment for a term which may extend to six months, or with fine which may extend to one hundred thousand rupees or with both.",
                        "plain_english_summary": "Punishes stealing, copying, or forwarding private digital data without permission and with dishonest intent.",
                        "urdu_summary": "بغیر اجازت اور بدنیتی سے کسی کا ڈیٹا کاپی کرنے یا آگے بھیجنے پر چھ ماہ تک قید یا ایک لاکھ روپے تک جرمانہ ہو سکتا ہے۔",
                        "penalty_summary": "Up to 6 months imprisonment and/or Rs. 100,000 fine",
                        "subsections": [],
                    },
                    {
                        "section_number": "14",
                        "title": "Electronic fraud",
                        "full_text": "Section 14: Whoever with the intent for wrongful gain interferes with or uses any information system, device or data or induces any person to enter into a relationship or deceives any person, which act or omission is likely to cause damage or harm to that person or any other person shall be punished with imprisonment for a term which may extend to two years or with fine which may extend to ten million rupees or with both.",
                        "plain_english_summary": "Covers online scams, phishing, and digital deception intended for wrongful financial or personal gain.",
                        "urdu_summary": "آن لائن دھوکہ دہی یا الیکٹرانک فراڈ کے مرتکب شخص کو دو سال تک قید یا ایک کروڑ روپے تک جرمانہ یا دونوں سزائیں ہو سکتی ہیں۔",
                        "penalty_summary": "Up to 2 years imprisonment and/or Rs. 10,000,000 fine",
                        "subsections": [],
                    },
                    {
                        "section_number": "16",
                        "title": "Unauthorized use of identity information",
                        "full_text": "Section 16(1): Whoever obtains, sells, possesses, transmits or uses another person's identity information without authorization shall be punished with imprisonment for a term which may extend to three years or with fine which may extend to five million rupees, or with both. (2) Any person whose identity information is obtained, sold, possessed, used or transmitted may apply to the Authority for securing, destroying, blocking access or preventing transmission of identity information.",
                        "plain_english_summary": "Punishes identity theft, fake profiles using someone's CNIC/photos/details, and unauthorized sharing of identity data.",
                        "urdu_summary": "کسی دوسرے شخص کی شناختی معلومات (شناختی کارڈ، تصاویر وغیرہ) غیر قانونی طور پر استعمال کرنے پر تین سال تک قید یا پچاس لاکھ روپے تک جرمانہ ہو سکتا ہے۔",
                        "penalty_summary": "Up to 3 years imprisonment and/or Rs. 5,000,000 fine",
                        "subsections": [],
                    },
                    {
                        "section_number": "20",
                        "title": "Offences against dignity of a natural person",
                        "full_text": "Section 20(1): Whoever intentionally and publicly exhibits or displays or transmits any information through any information system, which he knows to be false, and intimidates or harms the reputation or privacy of a natural person, shall be punished with imprisonment for a term which may extend to three years or with fine which may extend to one million rupees or with both.",
                        "plain_english_summary": "Addresses intentional online defamation and sharing false information to intimidate or harm an individual's reputation or privacy.",
                        "urdu_summary": "انٹرنیٹ پر جان بوجھ کر جھوٹی معلومات پھیلا کر کسی شخص کی ساکھ یا نجی زندگی کو نقصان پہنچانے پر تین سال تک قید یا دس لاکھ روپے جرمانہ ہو سکتا ہے۔",
                        "penalty_summary": "Up to 3 years imprisonment and/or Rs. 1,000,000 fine",
                        "subsections": [],
                    },
                    {
                        "section_number": "21",
                        "title": "Offences against modesty of a natural person and minor",
                        "full_text": "Section 21(1): Whoever intentionally and publicly exhibits or displays or transmits any information which superimposes a photograph of the face of a natural person over any sexually explicit image or video, or includes a photograph or a video of a natural person in sexually explicit conduct, or intimidates a natural person with any sexual act, or any cultivated act or blackmails or takes photograph or video without consent and distributes it, shall be punished with imprisonment for a term which may extend to five years or with fine which may extend to five million rupees or with both.",
                        "plain_english_summary": "Severely punishes online sexual harassment, deepfake/morphed explicit imagery, non-consensual sharing of private photos/videos, and blackmail.",
                        "urdu_summary": "کسی شخص کی نجی تصاویر یا ویڈیوز بغیر اجازت پھیلانے، جعلی تصاویر بنانے یا آن لائن ہراساں اور بلیک میل کرنے پر پانچ سال تک قید یا پچاس لاکھ روپے جرمانہ ہو سکتا ہے۔",
                        "penalty_summary": "Up to 5 years imprisonment and/or Rs. 5,000,000 fine",
                        "subsections": [],
                    },
                    {
                        "section_number": "24",
                        "title": "Cyber stalking",
                        "full_text": "Section 24(1): A person commits the offence of cyber stalking who, with the intent to coerce or intimidate or harass any person, uses information system, information system network, the Internet, website, electronic mail or any other similar means of communication to follow a person or contacts or attempts to contact such person to foster personal interaction repeatedly despite a clear indication of disinterest by such person, or monitors the use by a person of the internet, or takes a photograph or makes a video of any person and displays or distributes it without his consent in a manner that harms a person. (2) Whoever commits the offence specified in sub-section (1) shall be punished with imprisonment for a term which may extend to three years or with fine which may extend to one million rupees or with both.",
                        "plain_english_summary": "Prohibits repeated unwanted online contact, digital surveillance/monitoring, or unauthorized photo/video distribution to coerce, intimidate, or harass someone.",
                        "urdu_summary": "انٹرنیٹ یا سوشل میڈیا کے ذریعے کسی کو بار بار تنگ کرنے، ہراساں کرنے یا نگرانی کرنے (Cyber Stalking) پر تین سال تک قید یا دس لاکھ روپے تک جرمانہ ہو سکتا ہے۔",
                        "penalty_summary": "Up to 3 years imprisonment and/or Rs. 1,000,000 fine",
                        "subsections": [],
                    },
                ],
            }
        ],
    },
    {
        "title": "The Pakistan Penal Code, 1860",
        "short_title": "Pakistan Penal Code (PPC)",
        "act_number": "Act No. XLV of 1860",
        "year": 1860,
        "jurisdiction_code": "PK-FED",
        "category_slug": "criminal-law",
        "language": "en",
        "source_url": "https://pakistancode.gov.pk/english/UY2FqaJw1-apaUY2Fqa-apaUY2Npa5po-sg-jjjjjjjjjjjjj",
        "source_type": "molj_pk",
        "version_identifier": "PPC-1860-CONSOLIDATED",
        "effective_date": date(1862, 1, 1),
        "amendment_status": "Consolidated Federal Criminal Code",
        "summary": "General substantive penal code of Pakistan defining criminal offences and punishments including qatl, theft, extortion, cheating, forgery, and criminal intimidation.",
        "is_featured": True,
        "chapters": [
            {
                "chapter_number": "Chapter XVI & XVII",
                "title": "Offences Affecting Human Body & Property",
                "sections": [
                    {
                        "section_number": "302",
                        "title": "Punishment of qatl-i-amd",
                        "full_text": "Section 302: Whoever commits qatl-i-amd (intentional murder) shall, subject to the provisions of this Chapter be: (a) punished with death as qisas; (b) punished with death or imprisonment for life as ta'zir having regard to the facts and circumstances of the case, if the proof in either of the forms specified in section 304 is not available; or (c) punished with imprisonment of either description for a term which may extend to twenty-five years, where according to the Injunctions of Islam the punishment of qisas is not applicable.",
                        "plain_english_summary": "Prescribes punishments for intentional murder (qatl-i-amd), ranging from death as qisas/ta'zir to life imprisonment or up to 25 years depending on evidentiary proof.",
                        "urdu_summary": "قتلِ عمد کی سزا قصاص کے طور پر موت، یا تعزیر کے طور پر سزائے موت یا عمر قید (25 سال تک قید) حالات و شواہد کے مطابق مقرر کی گئی ہے۔",
                        "penalty_summary": "Death, life imprisonment, or up to 25 years imprisonment",
                        "subsections": [],
                    },
                    {
                        "section_number": "378",
                        "title": "Theft (Definition)",
                        "full_text": "Section 378: Whoever, intending to take dishonestly any movable property out of the possession of any person without that person's consent, moves that property in order to such taking, is said to commit theft.",
                        "plain_english_summary": "Defines theft as dishonestly moving movable property out of someone else's possession without their consent.",
                        "urdu_summary": "کسی شخص کی مرضی کے بغیر اس کے قبضے سے منقولہ جائیداد یا سامان بدنیتی سے لے جانے کو چوری کہا جاتا ہے۔",
                        "penalty_summary": "Definition section (punished under Section 379)",
                        "subsections": [],
                    },
                    {
                        "section_number": "379",
                        "title": "Punishment for theft",
                        "full_text": "Section 379: Whoever commits theft shall be punished with imprisonment of either description for a term which may extend to three years, or with fine, or with both.",
                        "plain_english_summary": "Punishes theft with imprisonment up to 3 years, a fine, or both.",
                        "urdu_summary": "چوری کرنے کی سزا تین سال تک قید، یا جرمانہ، یا دونوں سزائیں ہیں۔",
                        "penalty_summary": "Up to 3 years imprisonment, or fine, or both",
                        "subsections": [],
                    },
                    {
                        "section_number": "384",
                        "title": "Punishment for extortion",
                        "full_text": "Section 384: Whoever commits extortion shall be punished with imprisonment of either description for a term which may extend to three years, or with fine, or with both.",
                        "plain_english_summary": "Punishes forcing someone through fear of injury to hand over property or valuable security.",
                        "urdu_summary": "خوف یا دھمکی کے ذریعے کسی سے زبردستی رقم یا جائیداد وصول کرنے (بھتہ/extortion) کی سزا تین سال تک قید یا جرمانہ ہے۔",
                        "penalty_summary": "Up to 3 years imprisonment, or fine, or both",
                        "subsections": [],
                    },
                    {
                        "section_number": "420",
                        "title": "Cheating and dishonestly inducing delivery of property",
                        "full_text": "Section 420: Whoever cheats and thereby dishonestly induces the person deceived to deliver any property to any person, or to make, alter or destroy the whole or any part of a valuable security, or anything which is signed or sealed, and which is capable of being converted into a valuable security, shall be punished with imprisonment of either description for a term which may extend to seven years, and shall also be liable to fine.",
                        "plain_english_summary": "Criminalizes fraud/cheating that tricks a victim into handing over money, property, or signing valuable documents.",
                        "urdu_summary": "دھوکہ دہی سے کسی کو مال، رقم یا قیمتی دستاویزات دینے پر آمادہ کرنے کی سزا سات سال تک قید اور جرمانہ ہے۔",
                        "penalty_summary": "Up to 7 years imprisonment and fine",
                        "subsections": [],
                    },
                    {
                        "section_number": "465",
                        "title": "Punishment for forgery",
                        "full_text": "Section 465: Whoever commits forgery shall be punished with imprisonment of either description for a term which may extend to two years, or with fine, or with both.",
                        "plain_english_summary": "Punishes making false documents or electronic records to cause damage or support a false claim.",
                        "urdu_summary": "جعلی دستاویزات بنانے (جعل سازی) کی سزا دو سال تک قید یا جرمانہ یا دونوں ہیں۔",
                        "penalty_summary": "Up to 2 years imprisonment, or fine, or both",
                        "subsections": [],
                    },
                    {
                        "section_number": "506",
                        "title": "Punishment for criminal intimidation",
                        "full_text": "Section 506: Whoever commits the offence of criminal intimidation shall be punished with imprisonment of either description for a term which may extend to two years, or with fine, or with both; and if the threat be to cause death or grievous hurt, or to cause the destruction of any property by fire, or to cause an offence punishable with death or imprisonment for life, or with imprisonment for a term which may extend to seven years, shall be punished with imprisonment of either description for a term which may extend to seven years, or with fine, or with both.",
                        "plain_english_summary": "Punishes threatening someone with harm to person, reputation, or property (up to 2 years, or up to 7 years for death/grievous-hurt threats).",
                        "urdu_summary": "کسی کو جانی یا مالی نقصان کی دھمکی دینے پر دو سال تک قید، اور جان سے مارنے یا شدید نقصان کی دھمکی پر سات سال تک قید ہو سکتی ہے۔",
                        "penalty_summary": "Up to 2 years (or up to 7 years for death/grievous hurt threats)",
                        "subsections": [],
                    },
                    {
                        "section_number": "509",
                        "title": "Insulting modesty or causing sexual harassment",
                        "full_text": "Section 509: Whoever intending to insult the modesty of any woman, utters any word, makes any sound or gesture, or exhibits any object, intending that such word or sound shall be heard, or that such gesture or object shall be seen, by such woman, or intrudes upon the privacy of such woman; or conducts sexual advances, or demands sexual favours or uses written or verbal communication or physical conduct of a sexual nature which intends to annoy, insult, intimidate or threaten the other person or creates a hostile work environment, shall be punished with imprisonment which may extend to three years or with fine up to five hundred thousand rupees or with both.",
                        "plain_english_summary": "Criminalizes sexual harassment, unwelcome sexual advances, and insulting the modesty or privacy of a woman, including in workplaces.",
                        "urdu_summary": "کسی خاتون کی عزت و وقار کو مجروح کرنے یا جنسی ہراسانی (بشمول کام کی جگہ پر) کی سزا تین سال تک قید یا پانچ لاکھ روپے تک جرمانہ ہے۔",
                        "penalty_summary": "Up to 3 years imprisonment and/or Rs. 500,000 fine",
                        "subsections": [],
                    },
                ],
            }
        ],
    },
    {
        "title": "The Code of Criminal Procedure, 1898",
        "short_title": "Code of Criminal Procedure (CrPC)",
        "act_number": "Act No. V of 1898",
        "year": 1898,
        "jurisdiction_code": "PK-FED",
        "category_slug": "criminal-procedure",
        "language": "en",
        "source_url": "https://pakistancode.gov.pk/english/UY2FqaJw1-apaUY2Fqa-apaUY2Npa5po-sg-jjjjjjjjjjjjj",
        "source_type": "molj_pk",
        "version_identifier": "CRPC-1898-CONSOLIDATED",
        "effective_date": date(1898, 7, 1),
        "amendment_status": "Consolidated Criminal Procedure Code",
        "summary": "Governs criminal investigations, FIR registration, police arrest powers, judicial remand, trials, and post-arrest/pre-arrest bail in Pakistan.",
        "is_featured": True,
        "chapters": [
            {
                "chapter_number": "Part V & XXXIX",
                "title": "Information to Police, Arrest, Investigation, and Bail",
                "sections": [
                    {
                        "section_number": "54",
                        "title": "When police may arrest without warrant",
                        "full_text": "Section 54(1): Any police-officer may, without an order from a Magistrate and without a warrant, arrest any person who has been concerned in any cognizable offence or against whom a reasonable complaint has been made or credible information has been received, or a reasonable suspicion exists of his having been so concerned.",
                        "plain_english_summary": "Lists circumstances where police can arrest a person without a warrant, primarily in cognizable offences with credible suspicion.",
                        "urdu_summary": "قابلِ دست اندازی پولیس جرائم یا معتبر اطلاع کی صورت میں پولیس مجسٹریٹ کے وارنٹ کے بغیر گرفتار کر سکتی ہے۔",
                        "penalty_summary": "Procedural Arrest Authority",
                        "subsections": [],
                    },
                    {
                        "section_number": "154",
                        "title": "Information in cognizable cases (FIR)",
                        "full_text": "Section 154: Every information relating to the commission of a cognizable offence if given orally to an officer incharge of a police station, shall be reduced to writing by him or under his direction, and be read over to the informant; and every such information, whether given in writing or reduced to writing as aforesaid, shall be signed by the person giving it, and the substance thereof shall be entered in a book to be kept by such officer in such form as the Provincial Government may prescribe in this behalf.",
                        "plain_english_summary": "Requires the police station SHO to register a First Information Report (FIR) when informed about a cognizable offence.",
                        "urdu_summary": "قابلِ دست اندازی پولیس جرم کی اطلاع ملنے پر تھانے کا انچارج (SHO) فوری طور پر تحریری رپورٹ (FIR) درج کرنے کا پابند ہے۔",
                        "penalty_summary": "Mandatory FIR Registration",
                        "subsections": [],
                    },
                    {
                        "section_number": "167",
                        "title": "Procedure when investigation cannot be completed in twenty-four hours (Remand)",
                        "full_text": "Section 167(1): Whenever any person is arrested and detained in custody, and it appears that the investigation cannot be completed within the period of twenty-four hours fixed by section 61, the officer in charge of the police station shall forthwith transmit to the nearest Magistrate a copy of the entries in the diary and forward the accused to such Magistrate. (2) The Magistrate may authorize the detention of the accused in such custody as such Magistrate thinks fit, for a term not exceeding fifteen days in the whole.",
                        "plain_english_summary": "Mandates producing an arrested person before a Magistrate within 24 hours and limits police/judicial remand orders to 15 days at a time.",
                        "urdu_summary": "گرفتار شخص کو 24 گھنٹے کے اندر مجسٹریٹ کے سامنے پیش کرنا لازمی ہے، اور مجسٹریٹ تفتیش کے لیے زیادہ سے زیادہ 15 دن کا ریمانڈ دے سکتا ہے۔",
                        "penalty_summary": "24-hour production & 15-day remand cap",
                        "subsections": [],
                    },
                    {
                        "section_number": "497",
                        "title": "When bail may be taken in case of non-bailable offence",
                        "full_text": "Section 497(1): When any person accused of any non-bailable offence is arrested or detained without warrant by an officer in charge of a police station, or appears or is brought before a Court, he may be released on bail, but he shall not be so released if there appear reasonable grounds for believing that he has been guilty of an offence punishable with death or imprisonment for life or imprisonment for ten years: Provided that the Court may direct that any person under the age of sixteen years or any woman or any sick or infirm person accused of such an offence be released on bail. (2) If it appears to such officer or Court at any stage of the investigation, inquiry or trial that there are not reasonable grounds for believing that the accused has committed a non-bailable offence, but that there are sufficient grounds for further inquiry into his guilt, the accused shall, pending such inquiry, be released on bail.",
                        "plain_english_summary": "Governs post-arrest bail in non-bailable offences, including the rule of further inquiry and exceptions for minors under 16, women, and sick/infirm accused.",
                        "urdu_summary": "ناقابلِ ضمانت جرائم میں گرفتاری کے بعد ضمانت (Post-arrest bail) کے اصول، مزید تفتیش کی گنجائش اور خواتین/نابالغ/بیمار ملزمان کے لیے رعایت بیان کی گئی ہے۔",
                        "penalty_summary": "Post-Arrest Bail Procedure",
                        "subsections": [],
                    },
                    {
                        "section_number": "498",
                        "title": "Power to direct admission to bail or reduction of bail (Pre-arrest Bail)",
                        "full_text": "Section 498: The amount of every bond executed under this Chapter shall be fixed with due regard to the circumstances of the case, and shall not be excessive; and the High Court or Court of Session may, in any case, whether there be an appeal on conviction or not, direct that any person be admitted to bail, or that the bail required by a police-officer or Magistrate be reduced.",
                        "plain_english_summary": "Authorizes the Court of Session and High Court to grant pre-arrest (anticipatory) bail and reduce excessive bail bonds.",
                        "urdu_summary": "سیشن کورٹ اور ہائی کورٹ کو گرفتاری سے قبل ضمانت (Pre-arrest bail) دینے اور زیادہ ضمانتی مچلکے کم کرنے کا اختیار حاصل ہے۔",
                        "penalty_summary": "Pre-Arrest Bail Jurisdiction",
                        "subsections": [],
                    },
                ],
            }
        ],
    },
    {
        "title": "The Code of Civil Procedure, 1908",
        "short_title": "Code of Civil Procedure (CPC)",
        "act_number": "Act No. V of 1908",
        "year": 1908,
        "jurisdiction_code": "PK-FED",
        "category_slug": "civil-procedure",
        "language": "en",
        "source_url": "https://pakistancode.gov.pk/english/UY2FqaJw1-apaUY2Fqa-apaUY2Npa5po-sg-jjjjjjjjjjjjj",
        "source_type": "molj_pk",
        "version_identifier": "CPC-1908-CONSOLIDATED",
        "effective_date": date(1909, 1, 1),
        "amendment_status": "Consolidated Civil Procedure Code",
        "summary": "Regulates civil court jurisdiction, res judicata, decrees, appeals, High Court revisions, and temporary injunctions in Pakistan.",
        "is_featured": False,
        "chapters": [
            {
                "chapter_number": "Part I, VII & Order XXXIX",
                "title": "Jurisdiction of Civil Courts, Appeals, Revisions & Injunctions",
                "sections": [
                    {
                        "section_number": "9",
                        "title": "Courts to try all civil suits unless barred",
                        "full_text": "Section 9: The Courts shall (subject to the provisions herein contained) have jurisdiction to try all suits of a civil nature excepting suits of which their cognizance is either expressly or impliedly barred.",
                        "plain_english_summary": "Grants civil courts broad jurisdiction to hear all civil disputes unless specifically barred by law.",
                        "urdu_summary": "دیوانی عدالتوں کو تمام دیوانی مقدمات کی سماعت کا اختیار حاصل ہے سوائے ان کے جن کی سماعت کسی قانون کے تحت منع ہو۔",
                        "penalty_summary": "Civil Jurisdiction Rule",
                        "subsections": [],
                    },
                    {
                        "section_number": "11",
                        "title": "Res judicata",
                        "full_text": "Section 11: No Court shall try any suit or issue in which the matter directly and substantially in issue has been directly and substantially in issue in a former suit between the same parties, or between parties under whom they or any of them claim, litigating under the same title, in a Court competent to try such subsequent suit or the suit in which such issue has been subsequently raised, and has been heard and finally decided by such Court.",
                        "plain_english_summary": "Prevents the same parties from re-litigating a civil dispute or issue already finally decided by a competent court.",
                        "urdu_summary": "اگر کوئی دیوانی تنازع انہی فریقین کے درمیان مجاز عدالت سے حتمی طور پر فیصلہ ہو چکا ہو تو دوبارہ اسی موضوع پر نیا مقدمہ دائر نہیں کیا جا سکتا۔",
                        "penalty_summary": "Finality of Civil Judgments",
                        "subsections": [],
                    },
                    {
                        "section_number": "96",
                        "title": "Appeal from original decree",
                        "full_text": "Section 96(1): Save where otherwise expressly provided in the body of this Code or by any other law for the time being in force, an appeal shall lie from every decree passed by any Court exercising original jurisdiction to the Court authorized to hear appeals from the decisions of such Court.",
                        "plain_english_summary": "Provides the statutory right to file a first appeal against an original civil court decree.",
                        "urdu_summary": "ابتدائی دیوانی عدالت کے ہر حتمی فیصلے (Decree) کے خلاف مجاز اپیل کورٹ میں پہلی اپیل دائر کی جا سکتی ہے۔",
                        "penalty_summary": "Right of First Civil Appeal",
                        "subsections": [],
                    },
                    {
                        "section_number": "115",
                        "title": "Revision",
                        "full_text": "Section 115(1): The High Court may call for the record of any case which has been decided by any Court subordinate to such High Court and in which no appeal lies thereto, and if such subordinate Court appears (a) to have exercised a jurisdiction not vested in it by law, or (b) to have failed to exercise a jurisdiction so vested, or (c) to have acted in the exercise of its jurisdiction illegally or with material irregularity, the High Court may make such order in the case as it thinks fit.",
                        "plain_english_summary": "Allows High Courts (and District Courts under provincial amendments) to revise subordinate court orders involving jurisdictional errors or material illegality where no appeal lies.",
                        "urdu_summary": "اگر ماتحت عدالت نے اختیار سے تجاوز یا سنگین قانونی بے ضابطگی کی ہو اور اپیل کا حق نہ ہو تو ہائی کورٹ نگرانی (Revision) کی درخواست سن سکتی ہے۔",
                        "penalty_summary": "Revisional Jurisdiction",
                        "subsections": [],
                    },
                    {
                        "section_number": "Order 39 Rule 1-2",
                        "title": "Temporary injunctions and interlocutory orders (Stay Order)",
                        "full_text": "Order XXXIX Rules 1 and 2: Where in any suit it is proved by affidavit or otherwise that any property in dispute in a suit is in danger of being wasted, damaged or alienated by any party to the suit, or that the defendant threatens to remove or dispose of his property with a view to defrauding his creditors, the Court may by order grant a temporary injunction to restrain such act until the disposal of the suit or until further orders.",
                        "plain_english_summary": "Allows civil courts to issue temporary stay orders (injunctions) to protect disputed property or prevent irreparable harm during litigation.",
                        "urdu_summary": "مقدمے کے دوران متنازعہ جائیداد کی فروخت، نقصان یا منتقلی روکنے کے لیے عدالت عارضی حکمِ امتناعی (Stay Order) جاری کر سکتی ہے۔",
                        "penalty_summary": "Interim Injunctive Relief",
                        "subsections": [],
                    },
                ],
            }
        ],
    },
    {
        "title": "The Muslim Family Laws Ordinance, 1961",
        "short_title": "Muslim Family Laws Ordinance 1961",
        "act_number": "Ordinance No. VIII of 1961",
        "year": 1961,
        "jurisdiction_code": "PK-FED",
        "category_slug": "family-law",
        "language": "en",
        "source_url": "https://pakistancode.gov.pk/english/UY2FqaJw1-apaUY2Fqa-apaUY2Npa5po-sg-jjjjjjjjjjjjj",
        "source_type": "molj_pk",
        "version_identifier": "MFLO-1961-CONSOLIDATED",
        "effective_date": date(1961, 7, 15),
        "amendment_status": "Verified statutory baseline",
        "summary": "Regulates marriage registration (Nikahnama), restrictions on polygamy, talaq notice and 90-day reconciliation, khula, and spousal maintenance in Pakistan.",
        "is_featured": True,
        "chapters": [
            {
                "chapter_number": "Ordinance Provisions",
                "title": "Marriage Registration, Polygamy, Talaq & Maintenance",
                "sections": [
                    {
                        "section_number": "5",
                        "title": "Registration of marriages",
                        "full_text": "Section 5(1): Every marriage solemnized under Muslim Law shall be registered in accordance with the provisions of this Ordinance. (2) For the purpose of registration of marriages under this Ordinance, the Union Council shall grant licenses to one or more persons, to be called Nikah Registrars. (4) Whoever contravenes the provisions of sub-section (3) shall be punishable with simple imprisonment for a term which may extend to three months, or with fine which may extend to one thousand rupees, or with both.",
                        "plain_english_summary": "Mandates official registration of every Muslim marriage through a licensed Nikah Registrar and provides penalties for non-registration.",
                        "urdu_summary": "ہر مسلم نکاح کی باقاعدہ رجسٹریشن لائسنس یافتہ نکاح رجسٹرار کے ذریعے لازمی ہے، خلاف ورزی پر تین ماہ تک قید یا جرمانہ ہو سکتا ہے۔",
                        "penalty_summary": "Up to 3 months simple imprisonment and/or fine",
                        "subsections": [],
                    },
                    {
                        "section_number": "6",
                        "title": "Polygamy",
                        "full_text": "Section 6(1): No man, during the subsistence of an existing marriage, shall, except with the previous permission in writing of the Arbitration Council, contract another marriage, nor shall any such marriage contracted without such permission be registered under this Ordinance. (5) Any man who contracts another marriage without the permission of the Arbitration Council shall: (a) pay immediately the entire amount of the dower, whether prompt or deferred, due to the existing wife or wives; and (b) on conviction upon complaint be punishable with simple imprisonment which may extend to one year, or with fine which may extend to five thousand rupees, or with both.",
                        "plain_english_summary": "Requires prior written Arbitration Council permission before a second marriage; contracting one without permission triggers immediate payment of full dower and criminal penalty.",
                        "urdu_summary": "پہلی بیوی کی موجودگی میں مصالحتی کونسل کی تحریری اجازت کے بغیر دوسری شادی کرنے پر پورا حق مہر فوراً ادا کرنا ہوگا اور ایک سال تک قید یا جرمانہ ہو سکتا ہے۔",
                        "penalty_summary": "Immediate full dower payment + up to 1 year imprisonment and/or fine",
                        "subsections": [],
                    },
                    {
                        "section_number": "7",
                        "title": "Talaq (Notice and 90-day reconciliation period)",
                        "full_text": "Section 7(1): Any man who wishes to divorce his wife shall, as soon as may be after the pronouncement of talaq in any form whatsoever, give the Chairman notice in writing of his having done so, and shall supply a copy thereof to the wife. (2) Whoever contravenes the provisions of sub-section (1) shall be punishable with simple imprisonment for a term which may extend to one year or with fine which may extend to five thousand rupees or with both. (3) Save as provided in sub-section (5), a talaq unless revoked earlier, expressly or otherwise, shall not be effective until the expiration of ninety days from the day on which notice under sub-section (1) is delivered to the Chairman. (4) Within thirty days of the receipt of notice, the Chairman shall constitute an Arbitration Council for the purpose of bringing about a reconciliation between the parties.",
                        "plain_english_summary": "Requires written talaq notice to the Union Council Chairman and wife; establishes a 90-day reconciliation period before talaq becomes legally effective.",
                        "urdu_summary": "طلاق دینے کے بعد چیئرمین یونین کونسل کو تحریری نوٹس اور بیوی کو نقل دینا لازم ہے؛ نوٹس کی وصولی کے 90 دن بعد طلاق مؤثر ہوتی ہے تاکہ صلح کی کوشش کی جا سکے۔",
                        "penalty_summary": "Up to 1 year simple imprisonment and/or Rs. 5,000 fine for failing to notify",
                        "subsections": [],
                    },
                    {
                        "section_number": "8",
                        "title": "Dissolution of marriage otherwise than by talaq",
                        "full_text": "Section 8: Where the right to divorce has been duly delegated to the wife and she wishes to exercise that right, or where any of the parties to a marriage wishes to dissolve the marriage otherwise than by talaq, the provisions of section 7 shall, mutatis mutandis and so far as applicable, apply.",
                        "plain_english_summary": "Applies the Section 7 notice and reconciliation framework when a wife exercises delegated divorce (talaq-e-tafweez) or dissolution via court/khula.",
                        "urdu_summary": "تفویضِ طلاق یا عدالت کے ذریعے خلع/تنسیخِ نکاح کی صورت میں بھی دفعہ 7 کا طریقہ کار حسبِ ضرورت لاگو ہوتا ہے۔",
                        "penalty_summary": "Procedural Dissolutions",
                        "subsections": [],
                    },
                    {
                        "section_number": "9",
                        "title": "Maintenance",
                        "full_text": "Section 9(1): If any husband fails to maintain his wife adequately, or where there are more wives than one, fails to maintain them equitably, the wife, or all or any of the wives, may in addition to seeking any other legal remedy available apply to the Chairman who shall constitute an Arbitration Council to determine the matter, and the Arbitration Council may issue a certificate specifying the amount which shall be paid as maintenance by the husband. (3) Any amount payable under sub-section (1) or (2), if not paid in due time, shall be recoverable as arrears of land revenue.",
                        "plain_english_summary": "Enables a wife to obtain a maintenance certificate from the Arbitration Council (or Family Court) if the husband fails to provide adequate maintenance.",
                        "urdu_summary": "اگر شوہر بیوی کا نان نفقہ ادا نہ کرے تو بیوی مصالحتی کونسل یا فیملی کورٹ سے خرچہ مقرر کروا سکتی ہے جو واجب الادا رقم کے طور پر وصول کیا جا سکتا ہے۔",
                        "penalty_summary": "Recoverable as arrears of land revenue",
                        "subsections": [],
                    },
                ],
            }
        ],
    },
    {
        "title": "The Punjab Consumer Protection Act, 2005",
        "short_title": "Punjab Consumer Protection Act 2005",
        "act_number": "Punjab Act II of 2005",
        "year": 2005,
        "jurisdiction_code": "PK-PB",
        "category_slug": "consumer-protection",
        "language": "en",
        "source_url": "https://punjablaws.gov.pk/laws/477.html",
        "source_type": "provincial_assembly",
        "version_identifier": "PCPA-2005-PUNJAB",
        "effective_date": date(2005, 1, 25),
        "amendment_status": "Provincial Act (Punjab)",
        "summary": "Provincial consumer rights legislation for Punjab establishing manufacturer/provider liability for defective products and faulty services, and Consumer Court claims.",
        "is_featured": False,
        "chapters": [
            {
                "chapter_number": "Part II, III & VI",
                "title": "Liability for Defective Products, Faulty Services & Consumer Court Claims",
                "sections": [
                    {
                        "section_number": "4",
                        "title": "Liability for defective products",
                        "full_text": "Section 4(1): The manufacturer of a product shall be liable to a consumer for damages proximately caused by a characteristic of the product that renders the product defective when such damage arose from a reasonably anticipated use of the product by a consumer.",
                        "plain_english_summary": "Holds manufacturers legally liable in Punjab for damages caused by defective products during normal anticipated use.",
                        "urdu_summary": "پنجاب میں ناقص یا خراب مصنوعات سے صارف کو ہونے والے نقصان کا ذمہ دار مینوفیکچرر ہوگا۔",
                        "penalty_summary": "Civil damages & replacement/refund",
                        "subsections": [],
                    },
                    {
                        "section_number": "13",
                        "title": "Liability for faulty or defective services",
                        "full_text": "Section 13: A provider of services shall be liable to a consumer for damages proximately caused by the provision of services that have caused damage.",
                        "plain_english_summary": "Makes service providers liable for consumer harm or financial loss caused by faulty, negligent, or sub-standard services.",
                        "urdu_summary": "ناقص یا غیر معیاری خدمات فراہم کرنے والا ادارہ یا شخص صارف کے نقصان کا ازالہ کرنے کا پابند ہے۔",
                        "penalty_summary": "Civil damages / compensation",
                        "subsections": [],
                    },
                    {
                        "section_number": "25",
                        "title": "Filing of claim before Consumer Court",
                        "full_text": "Section 25(1): A consumer who has suffered damage, or Authority in other cases, shall, by written notice, call upon a manufacturer or provider of services that a product or service is defective or faulty, or the conduct of the manufacturer or service provider is in contravention of the provisions of this Act and he should remedy the defects or give damages where the consumer has suffered damage. (2) The manufacturer or service provider shall, within fifteen days of the receipt of the notice, remove the defect or pay the damages. (4) Where the manufacturer or service provider fails to respond or remedy within fifteen days, a claim may be filed in the Consumer Court within thirty days from the arising of the cause of action.",
                        "plain_english_summary": "Requires sending a 15-day written notice to the seller/service provider before filing a complaint in the Punjab Consumer Court within the statutory 30-day period.",
                        "urdu_summary": "پنجاب کنزیومر کورٹ میں دعویٰ دائر کرنے سے قبل دکاندار یا کمپنی کو 15 دن کا تحریری نوٹس دینا لازم ہے، بصورتِ دیگر 30 دن کے اندر عدالت سے رجوع کیا جا سکتا ہے۔",
                        "penalty_summary": "15-day notice + 30-day filing window",
                        "subsections": [],
                    },
                    {
                        "section_number": "26",
                        "title": "Powers of Consumer Court",
                        "full_text": "Section 26: If the Consumer Court finds that the product is defective or the service is faulty, it may order the defendant to remove the defect, replace the product, return the price or charges paid by the consumer, and pay compensation or damages along with reasonable costs.",
                        "plain_english_summary": "Empowers Consumer Courts in Punjab to order repairs, replacement, full price refund, and damages with litigation costs.",
                        "urdu_summary": "کنزیومر کورٹ خراب چیز تبدیل کرنے، پوری رقم واپس کرنے اور ہرجانہ ادا کرنے کا حکم جاری کر سکتی ہے۔",
                        "penalty_summary": "Refund, replacement, damages & costs",
                        "subsections": [],
                    },
                ],
            }
        ],
    },
    {
        "title": "The Payment of Wages Act, 1936",
        "short_title": "Payment of Wages Act 1936",
        "act_number": "Act No. IV of 1936",
        "year": 1936,
        "jurisdiction_code": "PK-FED",
        "category_slug": "employment-labour",
        "language": "en",
        "source_url": "https://pakistancode.gov.pk/english/UY2FqaJw1-apaUY2Fqa-apaUY2Npa5po-sg-jjjjjjjjjjjjj",
        "source_type": "molj_pk",
        "version_identifier": "PWA-1936-BASELINE",
        "effective_date": date(1937, 3, 28),
        "amendment_status": "Verified statutory baseline (subject to provincial adaptations)",
        "summary": "Protects employees and workers against arbitrary wage delays and unauthorized salary deductions, establishing wage-payment deadlines and claim remedies.",
        "is_featured": False,
        "chapters": [
            {
                "chapter_number": "Statutory Sections",
                "title": "Wage Periods, Timely Payment, Deductions & Claims",
                "sections": [
                    {
                        "section_number": "4",
                        "title": "Fixation of wage-periods",
                        "full_text": "Section 4(1): Every person responsible for the payment of wages under section 3 shall fix periods in respect of which such wages shall be payable. (2) No wage-period shall exceed one month.",
                        "plain_english_summary": "Requires employers to fix regular pay cycles and forbids any wage period longer than one month.",
                        "urdu_summary": "آجر کے لیے تنخواہ کی ادائیگی کا دورانیہ مقرر کرنا لازم ہے اور کوئی بھی دورانیہ ایک ماہ سے زیادہ نہیں ہو سکتا۔",
                        "penalty_summary": "Maximum 1-month wage period",
                        "subsections": [],
                    },
                    {
                        "section_number": "5",
                        "title": "Time of payment of wages",
                        "full_text": "Section 5(1): The wages of every person employed upon or in any railway, factory or industrial establishment shall be paid before the expiry of the seventh day (or tenth day where 1,000 or more persons are employed) after the last day of the wage-period. (2) Where the employment of any person is terminated by or on behalf of the employer, the wages earned by him shall be paid before the expiry of the second working day from the day on which his employment is terminated.",
                        "plain_english_summary": "Mandates paying monthly wages within 7–10 days after month-end and paying terminated employees within 2 working days.",
                        "urdu_summary": "ملازم کی تنخواہ مہینہ ختم ہونے کے سات سے دس دن کے اندر ادا کرنا لازمی ہے، اور برطرفی کی صورت میں دو کام کے دنوں کے اندر واجبات ادا کرنا ہوں گے۔",
                        "penalty_summary": "7-10 day payday / 2 working days on termination",
                        "subsections": [],
                    },
                    {
                        "section_number": "7",
                        "title": "Deductions which may be made from wages",
                        "full_text": "Section 7(1): Notwithstanding the provisions of sub-section (2) of section 47 of the Railways Act, 1890, the wages of an employed person shall be paid to him without deductions of any kind except those authorized by or under this Act (such as fines, absence from duty, damage or loss directly attributable to neglect, housing/amenities supplied, or income tax).",
                        "plain_english_summary": "Prohibits arbitrary salary cuts; employers may deduct only strictly authorized items like lawful tax, unexcused absence, or specific approved advances.",
                        "urdu_summary": "قانون کی اجازت کے بغیر ملازم کی تنخواہ سے کوئی کٹوتی نہیں کی جا سکتی، صرف جائز ٹیکس یا غیر حاضری وغیرہ کی مجاز کٹوتی ہو سکتی ہے۔",
                        "penalty_summary": "Prohibition of Unauthorized Deductions",
                        "subsections": [],
                    },
                    {
                        "section_number": "15",
                        "title": "Claims arising out of deductions from wages or delay in payment",
                        "full_text": "Section 15(2): Where contrary to the provisions of this Act any deduction has been made from the wages of an employed person, or any payment of wages has been delayed, such person himself, or any legal practitioner or registered trade union official, may apply to the Authority for a direction under sub-section (3) for refund of the amount deducted or payment of the delayed wages, together with compensation.",
                        "plain_english_summary": "Allows workers to file a formal claim before the Labour Authority to recover unpaid or illegally deducted wages plus statutory compensation.",
                        "urdu_summary": "تنخواہ میں ناجائز کٹوتی یا تاخیر کی صورت میں ملازم لیبر اتھارٹی کو رقم کی واپسی اور ہرجانے کی درخواست دے سکتا ہے۔",
                        "penalty_summary": "Refund of wages + compensation",
                        "subsections": [],
                    },
                ],
            }
        ],
    },
]


def _get_or_create_role(name: str, display: str, desc: str) -> Role:
    role = Role.query.filter_by(name=name).first()
    if role is None:
        role = Role(name=name, display_name=display, description=desc, is_system=True)
        db.session.add(role)
        db.session.flush()
    return role


def _seed_roles_and_users() -> dict[str, User]:
    perms: dict[str, Permission] = {}
    for code, name, mod in PERMISSIONS_SPEC:
        p = Permission.query.filter_by(code=code).first()
        if p is None:
            p = Permission(code=code, name=name, module=mod)
            db.session.add(p)
            db.session.flush()
        perms[code] = p

    roles: dict[str, Role] = {}
    for r_name, disp, desc in ROLES_SPEC:
        roles[r_name] = _get_or_create_role(r_name, disp, desc)

    # Attach permissions to roles
    roles["public_visitor"].permissions = [perms["legal.read"]]
    roles["student_researcher"].permissions = [
        perms["legal.read"],
        perms["chat.ask"],
        perms["research.manage"],
        perms["documents.upload"],
    ]
    roles["reviewer"].permissions = [
        perms["legal.read"],
        perms["chat.ask"],
        perms["research.manage"],
        perms["documents.upload"],
        perms["evaluation.review"],
    ]
    roles["administrator"].permissions = list(perms.values())

    demo_accounts = [
        (
            "admin",
            "Adv. Usman Tariq (Admin)",
            os.environ.get("ADMIN_EMAIL", "admin@legallens.pk").strip().lower(),
            os.environ.get("ADMIN_PASSWORD", "Admin@12345"),
            "LegalLens PK Corpus Governance",
            "Platform Administrator",
            "administrator",
        ),
        (
            "reviewer",
            "Dr. Ayesha Siddiqui (Reviewer)",
            "reviewer@legallens.pk",
            "Reviewer@12345",
            "Faculty of Law, Islamabad",
            "Senior Legal Reviewer",
            "reviewer",
        ),
        (
            "researcher",
            "Hamza Raza (LLB Researcher)",
            "researcher@legallens.pk",
            "Research@12345",
            "Lahore University Legal Clinic",
            "LLB Final Year Student",
            "student_researcher",
        ),
    ]

    users: dict[str, User] = {}
    for key, full_name, email, pw, org, desig, role_name in demo_accounts:
        user = User.query.filter_by(email=email).first()
        if user is None:
            user = User(
                full_name=full_name,
                email=email,
                organization=org,
                designation=desig,
                preferred_language="en",
                is_active=True,
                is_verified=True,
            )
            user.set_password(pw)
            db.session.add(user)
            db.session.flush()
            db.session.add(UserRole(user_id=user.id, role_id=roles[role_name].id, is_primary=True))
            db.session.add(
                ResearchFolder(
                    user_id=user.id,
                    name="General Research",
                    description="Default folder for Pakistani statutory research.",
                    color="#18B6A4",
                )
            )
        users[key] = user

    db.session.commit()
    return users


def _seed_taxonomy_and_corpus(admin_user: User) -> list[LegalSection]:
    jurisdictions: dict[str, Jurisdiction] = {}
    for name, code, level, desc in JURISDICTIONS_SPEC:
        j = Jurisdiction.query.filter_by(code=code).first()
        if j is None:
            j = Jurisdiction(name=name, code=code, level=level, description=desc)
            db.session.add(j)
            db.session.flush()
        jurisdictions[code] = j

    categories: dict[str, LegalCategory] = {}
    categories_by_name: dict[str, LegalCategory] = {}
    for name, slug, desc, icon, order in CATEGORIES_SPEC:
        c = LegalCategory.query.filter_by(slug=slug).first()
        if c is None:
            c = LegalCategory(name=name, slug=slug, description=desc, icon=icon, sort_order=order)
            db.session.add(c)
            db.session.flush()
        categories[slug] = c
        categories_by_name[name] = c

    for term, lang, norm, cat_name in KEYWORDS_SPEC:
        if LegalKeyword.query.filter_by(term=term).first() is None:
            cat = categories_by_name.get(cat_name)
            db.session.add(
                LegalKeyword(
                    term=term,
                    language=lang,
                    normalized_term=norm,
                    category_id=cat.id if cat else None,
                )
            )

    all_sections: list[LegalSection] = []
    created_acts: list[LegalAct] = []

    for act_spec in CORPUS_ACTS:
        act = LegalAct.query.filter_by(short_title=act_spec["short_title"]).first()
        if act is None:
            jur = jurisdictions[act_spec["jurisdiction_code"]]
            act = LegalAct(
                title=act_spec["title"],
                short_title=act_spec["short_title"],
                act_number=act_spec["act_number"],
                year=act_spec["year"],
                jurisdiction_id=jur.id,
                language=act_spec["language"],
                source_url=act_spec["source_url"],
                source_type=act_spec["source_type"],
                version_identifier=act_spec["version_identifier"],
                verification_date=date.today(),
                effective_date=act_spec["effective_date"],
                amendment_status=act_spec["amendment_status"],
                processing_status="verified",
                summary=act_spec["summary"],
                is_featured=act_spec["is_featured"],
                is_published=True,
                created_by=admin_user.id,
            )
            db.session.add(act)
            db.session.flush()

            cat = categories[act_spec["category_slug"]]
            db.session.add(ActCategory(act_id=act.id, category_id=cat.id, is_primary=True))

            ver = DocumentVersion(
                act_id=act.id,
                version_label=f"Verified ({act.version_identifier})",
                version_identifier=act.version_identifier,
                effective_date=act.effective_date,
                verification_date=date.today(),
                source_url=act.source_url,
                is_current=True,
            )
            db.session.add(ver)
            db.session.flush()

            sec_count = 0
            chunk_count = 0
            for c_idx, chap_spec in enumerate(act_spec["chapters"], start=1):
                chap = LegalChapter(
                    version_id=ver.id,
                    chapter_number=chap_spec["chapter_number"],
                    title=chap_spec["title"],
                    sort_order=c_idx,
                )
                db.session.add(chap)
                db.session.flush()

                for s_idx, sec_spec in enumerate(chap_spec["sections"], start=1):
                    sec = LegalSection(
                        chapter_id=chap.id,
                        act_id=act.id,
                        section_number=sec_spec["section_number"],
                        title=sec_spec["title"],
                        full_text=sec_spec["full_text"],
                        plain_english_summary=sec_spec["plain_english_summary"],
                        urdu_summary=sec_spec["urdu_summary"],
                        penalty_summary=sec_spec["penalty_summary"],
                        sort_order=s_idx,
                    )
                    db.session.add(sec)
                    db.session.flush()
                    all_sections.append(sec)
                    sec_count += 1

                    for sub_idx, (sub_lbl, sub_txt) in enumerate(sec_spec.get("subsections", []), start=1):
                        db.session.add(
                            LegalSubsection(
                                section_id=sec.id,
                                subsection_label=sub_lbl,
                                content=sub_txt,
                                sort_order=sub_idx,
                            )
                        )

                    chunk_body = (
                        f"{act.title} | Section {sec.section_number}: {sec.title}\n"
                        f"{sec.full_text}\n"
                        f"Plain Explanation: {sec.plain_english_summary}"
                    )
                    chunk = LegalChunk(
                        section_id=sec.id,
                        act_id=act.id,
                        chunk_index=0,
                        chunk_text=chunk_body,
                        token_count=len(chunk_body.split()),
                        char_count=len(chunk_body),
                        heading_context=f"{act.short_title} > {chap.chapter_number} > Section {sec.section_number}",
                        language="en",
                        metadata_json=json.dumps(
                            {
                                "act_short_title": act.short_title,
                                "section_number": sec.section_number,
                                "jurisdiction": jur.name,
                            }
                        ),
                    )
                    db.session.add(chunk)
                    db.session.flush()
                    db.session.add(
                        SourceReference(
                            chunk_id=chunk.id,
                            act_id=act.id,
                            source_title=act.title,
                            source_url=act.source_url,
                            publisher=act.source_type,
                            verified_by=admin_user.id,
                            verified_at=datetime.now(timezone.utc),
                            reliability_tier="official_primary",
                        )
                    )
                    chunk_count += 1

            db.session.add(
                IngestionLog(
                    act_id=act.id,
                    initiated_by=admin_user.id,
                    source_name=act.source_url,
                    source_type="structured_seed",
                    status="completed",
                    sections_extracted=sec_count,
                    chunks_created=chunk_count,
                    duration_ms=25,
                )
            )
        created_acts.append(act)

    # Seed curated collections
    collections_spec = [
        ("Digital & Cyber Rights Pack", "digital-cyber-rights", "Constitution Art. 19/19A + PECA 2016 digital offences.", ["Constitution of Pakistan 1973", "PECA 2016"]),
        ("Criminal Justice & Bail Essentials", "criminal-justice-bail", "Core PPC offences and CrPC FIR/arrest/bail provisions.", ["Pakistan Penal Code (PPC)", "Code of Criminal Procedure (CrPC)"]),
        ("Citizen, Family & Consumer Protections", "citizen-family-consumer", "Muslim Family Laws, Punjab Consumer Protection, and Payment of Wages.", ["Muslim Family Laws Ordinance 1961", "Punjab Consumer Protection Act 2005", "Payment of Wages Act 1936"]),
    ]
    for cname, cslug, cdesc, act_shorts in collections_spec:
        if LegalCollection.query.filter_by(slug=cslug).first() is None:
            col = LegalCollection(
                name=cname,
                slug=cslug,
                description=cdesc,
                curator_id=admin_user.id,
                is_public=True,
            )
            db.session.add(col)
            for short in act_shorts:
                a_obj = LegalAct.query.filter_by(short_title=short).first()
                if a_obj:
                    col.acts.append(a_obj)

    db.session.commit()
    if not all_sections:
        all_sections = LegalSection.query.all()
    return all_sections


def _seed_evaluation_questions() -> int:
    """Seed 210 realistic multilingual evaluation questions (EN, UR, Roman Urdu + Unanswerable)."""
    if EvaluationQuestion.query.count() >= 200:
        return EvaluationQuestion.query.count()

    # Map (short_title, section_number) -> LegalSection
    sec_map: dict[tuple[str, str], LegalSection] = {}
    for sec in LegalSection.query.join(LegalAct).all():
        sec_map[(sec.act.short_title, sec.section_number)] = sec

    # Core curated templates per legal section across EN, UR, Roman Urdu
    core_templates = [
        ("PECA 2016", "14", [
            ("What is the legal punishment for online fraud in Pakistan?", "en", "semantic", "easy"),
            ("What does Section 14 of PECA 2016 say about electronic fraud and fine?", "en", "exact_section", "easy"),
            ("What penalty applies for deceiving someone through an electronic device for wrongful gain?", "en", "complex", "medium"),
            ("پاکستان میں آن لائن فراڈ یا الیکٹرانک دھوکہ دہی کی قانونی سزا کیا ہے؟", "ur", "semantic", "easy"),
            ("پیکا 2016 کی دفعہ 14 الیکٹرانک فراڈ کے بارے میں کیا کہتی ہے؟", "ur", "exact_section", "medium"),
            ("Pakistan mein online fraud ya electronic dhoka ki saza kya hai?", "roman_ur", "semantic", "easy"),
            ("PECA section 14 ke mutabiq online dhokadhadi par kitna jurmana aur qaid hai?", "roman_ur", "exact_section", "medium"),
        ]),
        ("PECA 2016", "3", [
            ("What is the punishment for unauthorized access to a computer system or hacking in Pakistan?", "en", "semantic", "easy"),
            ("Explain Section 3 of the Prevention of Electronic Crimes Act 2016.", "en", "exact_section", "easy"),
            ("پاکستان میں کسی کے کمپیوٹر یا ڈیٹا تک غیر مجاز رسائی (ہیکنگ) کی سزا کیا ہے؟", "ur", "semantic", "medium"),
            ("Kisi ke computer ya system mein bina ijazat hacking karne ki kya saza hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("PECA 2016", "16", [
            ("What does Pakistani cyber law say about identity theft and unauthorized use of CNIC or identity data?", "en", "semantic", "medium"),
            ("Under PECA Section 16, how can a victim block unauthorized transmission of their identity information?", "en", "complex", "medium"),
            ("کسی کی شناختی معلومات یا شناختی کارڈ کا غیر قانونی استعمال کرنے پر کیا سزا ہے؟", "ur", "semantic", "medium"),
            ("Agar koi kisi ki identity information ya CNIC bina ijazat use kare to kya qanoon hai?", "roman_ur", "semantic", "medium"),
        ]),
        ("PECA 2016", "20", [
            ("What is the punishment for online defamation or harming reputation with false digital information?", "en", "semantic", "medium"),
            ("What does Section 20 of PECA 2016 state regarding dignity of a natural person?", "en", "exact_section", "easy"),
            ("انٹرنیٹ پر جھوٹی خبر پھیلا کر کسی کی ساکھ متاثر کرنے کی کیا سزا ہے؟", "ur", "semantic", "medium"),
            ("Social media par jhooti post se kisi ki izzat kharab karne ki saza kya hai?", "roman_ur", "semantic", "medium"),
        ]),
        ("PECA 2016", "21", [
            ("What law punishes sharing private photos or morphed explicit images without consent in Pakistan?", "en", "semantic", "medium"),
            ("What is the maximum imprisonment under Section 21 of PECA 2016?", "en", "exact_section", "medium"),
            ("بغیر اجازت نجی تصاویر پھیلانے یا بلیک میل کرنے کی سزا پیکا میں کیا ہے؟", "ur", "semantic", "medium"),
            ("Bina ijazat kisi ki private photo upload karne ya blackmail karne ki saza kya hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("PECA 2016", "24", [
            ("How does Pakistani law define and punish cyber stalking?", "en", "semantic", "easy"),
            ("Does repeatedly messaging someone online despite disinterest violate PECA Section 24?", "en", "complex", "medium"),
            ("سائبر اسٹاکنگ یعنی انٹرنیٹ پر بار بار ہراساں کرنے کی سزا کیا ہے؟", "ur", "semantic", "easy"),
            ("Online bar bar message kar ke kisi ko harasan karne yani cyber stalking ki saza kya hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("Constitution of Pakistan 1973", "4", [
            ("What does Article 4 of the Constitution of Pakistan guarantee regarding treatment in accordance with law?", "en", "exact_section", "easy"),
            ("آئینِ پاکستان کا آرٹیکل 4 قانون کے مطابق سلوک کے بارے میں کیا کہتا ہے؟", "ur", "exact_section", "medium"),
            ("Constitution ke Article 4 mein har shehri ke liye kya qanooni tahaffuz hai?", "roman_ur", "exact_section", "medium"),
        ]),
        ("Constitution of Pakistan 1973", "9", [
            ("Which constitutional article protects the right to life and liberty in Pakistan?", "en", "semantic", "easy"),
            ("آئین میں زندگی اور ذاتی آزادی کے تحفظ کا کون سا آرٹیکل ہے؟", "ur", "semantic", "easy"),
            ("Zindagi aur azaadi ke tahaffuz ka article Pakistan ke aaeen mein kaunsa hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("Constitution of Pakistan 1973", "10A", [
            ("What is the constitutional right to a fair trial in Pakistan?", "en", "semantic", "easy"),
            ("Explain Article 10A of the Constitution of Pakistan 1973.", "en", "exact_section", "easy"),
            ("آئین کے آرٹیکل 10A کے تحت منصفانہ سماعت کا حق کیا ہے؟", "ur", "exact_section", "medium"),
            ("Aaeen ke Article 10A ke mutabiq fair trial ka haq kya hai?", "roman_ur", "exact_section", "easy"),
        ]),
        ("Constitution of Pakistan 1973", "14", [
            ("Does the Constitution of Pakistan prohibit torture for extracting evidence?", "en", "semantic", "medium"),
            ("کیا آئینِ پاکستان شہادت لینے کے لیے تشدد اور گھر کی رازداری کی خلاف ورزی سے منع کرتا ہے؟", "ur", "semantic", "medium"),
            ("Kya Pakistan ka aaeen gawah ya saboot lene ke liye tashaddud se mana karta hai?", "roman_ur", "semantic", "medium"),
        ]),
        ("Constitution of Pakistan 1973", "19", [
            ("What are the constitutional limits on freedom of speech and press under Article 19?", "en", "complex", "medium"),
            ("آئین کے آرٹیکل 19 میں اظہارِ رائے کی آزادی اور اس کی حدود کیا ہیں؟", "ur", "exact_section", "medium"),
            ("Article 19 ke mutabiq izhar e raye ki azaadi par kya pabandiyan ho sakti hain?", "roman_ur", "semantic", "medium"),
        ]),
        ("Constitution of Pakistan 1973", "19A", [
            ("What does Article 19A say about citizens' right to information?", "en", "exact_section", "easy"),
            ("عوام کو سرکاری معلومات تک رسائی کا آئینی حق کس آرٹیکل میں دیا گیا ہے؟", "ur", "semantic", "easy"),
            ("Right to information ka haq kis article mein hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("Constitution of Pakistan 1973", "25", [
            ("What does Article 25 of the Constitution say about equality of citizens and gender discrimination?", "en", "semantic", "easy"),
            ("آئینِ پاکستان میں تمام شہریوں کی برابری اور خواتین کے تحفظ کا کون سا آرٹیکل ہے؟", "ur", "semantic", "medium"),
            ("Tamam shehriyon ki barabari aur equality before law kis article mein likhi hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("Constitution of Pakistan 1973", "199", [
            ("When can an aggrieved person file a writ petition in a High Court under Article 199?", "en", "complex", "hard"),
            ("آرٹیکل 199 کے تحت ہائی کورٹ میں رٹ پٹیشن کب دائر کی جا سکتی ہے؟", "ur", "exact_section", "hard"),
            ("High court mein Article 199 ke tehat writ petition kab dakhil ki ja sakti hai?", "roman_ur", "exact_section", "medium"),
        ]),
        ("Pakistan Penal Code (PPC)", "302", [
            ("What are the punishments for intentional murder (qatl-i-amd) under PPC Section 302?", "en", "exact_section", "easy"),
            ("تعزیراتِ پاکستان کی دفعہ 302 کے تحت قتلِ عمد کی کیا سزا ہے؟", "ur", "exact_section", "easy"),
            ("PPC dafa 302 mein qatal ki saza kya bayan ki gayi hai?", "roman_ur", "exact_section", "easy"),
        ]),
        ("Pakistan Penal Code (PPC)", "379", [
            ("What is the punishment for theft under Section 379 of the Pakistan Penal Code?", "en", "exact_section", "easy"),
            ("پاکستان پینل کوڈ کے تحت چوری کی سزا کتنی قید اور جرمانہ ہے؟", "ur", "semantic", "easy"),
            ("Pakistan mein chori karne ki saza PPC ke mutabiq kya hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("Pakistan Penal Code (PPC)", "420", [
            ("What is Section 420 of the Pakistan Penal Code regarding cheating and property fraud?", "en", "exact_section", "easy"),
            ("How many years imprisonment is prescribed under PPC Section 420 for dishonestly inducing delivery of property?", "en", "simple", "easy"),
            ("دفعہ 420 تعزیراتِ پاکستان دھوکہ دہی کے بارے میں کیا سزا دیتی ہے؟", "ur", "exact_section", "easy"),
            ("Dafa 420 mein dhoka de kar jaidad ya paisay lene ki kya saza hai?", "roman_ur", "exact_section", "easy"),
        ]),
        ("Pakistan Penal Code (PPC)", "465", [
            ("What is the punishment for forgery under PPC Section 465?", "en", "exact_section", "easy"),
            ("جعلی دستاویزات بنانے (جعل سازی) کی سزا تعزیراتِ پاکستان میں کیا ہے؟", "ur", "semantic", "medium"),
            ("Jaali kagazat ya forgery karne ki saza kya hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("Pakistan Penal Code (PPC)", "506", [
            ("What is the punishment for criminal intimidation and death threats under PPC Section 506?", "en", "semantic", "medium"),
            ("جان سے مارنے کی دھمکی دینے پر دفعہ 506 کے تحت کتنی سزا ہو سکتی ہے؟", "ur", "semantic", "medium"),
            ("Jaan se marne ki dhamki dene par PPC section 506 ki saza kya hai?", "roman_ur", "exact_section", "medium"),
        ]),
        ("Pakistan Penal Code (PPC)", "509", [
            ("What does Section 509 of the PPC say about workplace sexual harassment and insulting modesty?", "en", "semantic", "medium"),
            ("خواتین کو ہراساں کرنے یا عزت مجروح کرنے کی سزا دفعہ 509 میں کیا ہے؟", "ur", "exact_section", "medium"),
            ("Work place par sexual harassment ya aurat ki tazleel ki saza section 509 mein kya hai?", "roman_ur", "semantic", "medium"),
        ]),
        ("Code of Criminal Procedure (CrPC)", "54", [
            ("When can a police officer arrest a person without a warrant in Pakistan?", "en", "semantic", "medium"),
            ("پولیس وارنٹ کے بغیر کسی شہری کو کب گرفتار کر سکتی ہے؟", "ur", "semantic", "medium"),
            ("Police bina warrant giraftari kab kar sakti hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("Code of Criminal Procedure (CrPC)", "154", [
            ("How is an FIR registered in a cognizable case under CrPC Section 154?", "en", "exact_section", "easy"),
            ("تھانے میں ایف آئی آر درج کرانے کا قانون دفعہ 154 کیا ہے؟", "ur", "exact_section", "easy"),
            ("Thane mein FIR darj karwane ka qanoon CrPC section 154 kya kehta hai?", "roman_ur", "exact_section", "easy"),
        ]),
        ("Code of Criminal Procedure (CrPC)", "167", [
            ("Within how many hours must an arrested person be presented before a Magistrate, and what is the remand limit?", "en", "complex", "medium"),
            ("گرفتاری کے بعد ملزم کو کتنے گھنٹوں میں مجسٹریٹ کے سامنے پیش کرنا ضروری ہے؟", "ur", "semantic", "medium"),
            ("Giraftari ke baad mulzim ko adalat mein kitne ghanton mein pesh karna hota hai aur remand kitna hota hai?", "roman_ur", "complex", "medium"),
        ]),
        ("Code of Criminal Procedure (CrPC)", "497", [
            ("What are the rules for post-arrest bail in non-bailable offences under CrPC Section 497?", "en", "complex", "hard"),
            ("When can women, minors under 16, or sick persons get bail in non-bailable offences?", "en", "complex", "medium"),
            ("ضابطہ فوجداری کی دفعہ 497 کے تحت گرفتاری کے بعد ضمانت کب مل سکتی ہے؟", "ur", "exact_section", "medium"),
            ("CrPC dafa 497 ke mutabiq giraftari ke baad zamanat kaise aur kin halat mein milti hai?", "roman_ur", "exact_section", "medium"),
        ]),
        ("Code of Criminal Procedure (CrPC)", "498", [
            ("Which section governs pre-arrest bail and reduction of excessive bail bonds in Pakistan?", "en", "semantic", "medium"),
            ("گرفتاری سے قبل ضمانت (Pre-arrest bail) کس دفعہ کے تحت لی جاتی ہے؟", "ur", "semantic", "medium"),
            ("Giraftari se pehle zamanat yani pre-arrest bail kis section ke tehat hoti hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("Code of Civil Procedure (CPC)", "9", [
            ("What is the jurisdiction of civil courts under Section 9 of the CPC?", "en", "exact_section", "easy"),
            ("دیوانی عدالتوں کے اختیارات دفعہ 9 ضابطہ دیوانی میں کیا ہیں؟", "ur", "exact_section", "medium"),
        ]),
        ("Code of Civil Procedure (CPC)", "11", [
            ("What is the rule of res judicata under Section 11 of the Code of Civil Procedure?", "en", "exact_section", "medium"),
            ("ضابطہ دیوانی کی دفعہ 11 (Res Judicata) کے تحت ایک ہی معاملے پر دوبارہ مقدمہ کیوں نہیں ہو سکتا؟", "ur", "complex", "hard"),
            ("CPC section 11 res judicata ka matlab kya hai?", "roman_ur", "exact_section", "medium"),
        ]),
        ("Code of Civil Procedure (CPC)", "96", [
            ("Can a party file an appeal against an original civil court decree under Section 96 CPC?", "en", "simple", "easy"),
        ]),
        ("Code of Civil Procedure (CPC)", "115", [
            ("When can the High Court exercise revisional jurisdiction under Section 115 of the CPC?", "en", "complex", "hard"),
            ("ہائی کورٹ دیوانی معاملات میں دفعہ 115 کے تحت نگرانی کا اختیار کب استعمال کرتی ہے؟", "ur", "exact_section", "hard"),
        ]),
        ("Code of Civil Procedure (CPC)", "Order 39 Rule 1-2", [
            ("How can a party obtain a temporary stay order (injunction) to protect disputed property in a civil suit?", "en", "semantic", "medium"),
            ("دیوانی مقدمے میں متنازعہ جائیداد پر عارضی حکمِ امتناعی (Stay Order) کیسے لیا جاتا ہے؟", "ur", "semantic", "medium"),
            ("Jaidad ke mukadma mein stay order kis qanoon ke tehat milta hai?", "roman_ur", "semantic", "medium"),
        ]),
        ("Muslim Family Laws Ordinance 1961", "5", [
            ("Is Nikah registration mandatory under Pakistani law and what is the penalty for failing to register?", "en", "semantic", "easy"),
            ("نکاح نامہ رجسٹر کروانا کیوں ضروری ہے اور خلاف ورزی پر کیا سزا ہے؟", "ur", "semantic", "easy"),
            ("Nikah register na karwane ki kya saza hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("Muslim Family Laws Ordinance 1961", "6", [
            ("What permission is required before contracting a second marriage under Section 6 of the MFLO 1961?", "en", "complex", "medium"),
            ("What happens if a husband contracts a second marriage without Arbitration Council permission?", "en", "complex", "medium"),
            ("پہلی بیوی کی موجودگی میں دوسری شادی کے لیے کیا قانونی اجازت ضروری ہے؟", "ur", "semantic", "medium"),
            ("Pehli biwi ki ijazat aur arbitration council ke baghair doosri shadi karne par kya saza aur haq mehr ka hukam hai?", "roman_ur", "complex", "medium"),
        ]),
        ("Muslim Family Laws Ordinance 1961", "7", [
            ("How long is the reconciliation period after a talaq notice to the Union Council Chairman?", "en", "semantic", "easy"),
            ("What is the legal procedure for Talaq under Section 7 of Muslim Family Laws Ordinance 1961?", "en", "exact_section", "easy"),
            ("طلاق کا قانونی طریقہ کار اور 90 دن کی عدت/صلح کی مدت کیا ہے؟", "ur", "semantic", "easy"),
            ("Talaq dene ke baad union council notice aur 90 din ka qanoon kya hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("Muslim Family Laws Ordinance 1961", "9", [
            ("How can a wife claim maintenance if her husband fails to maintain her adequately?", "en", "semantic", "easy"),
            ("شوہر کی جانب سے نان نفقہ نہ دینے پر بیوی کس طرح قانونی کارروائی کر سکتی ہے؟", "ur", "semantic", "easy"),
            ("Agar shohar biwi ka kharcha ya naan nafaqa na de to kya qanooni rasta hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("Punjab Consumer Protection Act 2005", "4", [
            ("Is a manufacturer in Punjab legally liable for damages caused by a defective product?", "en", "semantic", "easy"),
            ("پنجاب کنزیومر پروٹیکشن ایکٹ کے تحت ناقص مصنوعات پر مینوفیکچرر کی کیا ذمہ داری ہے؟", "ur", "semantic", "medium"),
            ("Punjab mein nakara ya defective product par company ke khilaf kya qanoon hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("Punjab Consumer Protection Act 2005", "25", [
            ("What is the notice period and time limit to file a claim in a Punjab Consumer Court?", "en", "complex", "medium"),
            ("پنجاب کنزیومر کورٹ میں شکایت دائر کرنے کے لیے نوٹس کی مدت کتنی ہے؟", "ur", "semantic", "medium"),
            ("Punjab consumer court mein shikayat karne se pehle kitne din ka notice dena hota hai?", "roman_ur", "semantic", "medium"),
        ]),
        ("Payment of Wages Act 1936", "5", [
            ("Within how many days must an employer pay wages at the end of a month or upon termination?", "en", "complex", "medium"),
            ("ملازمت ختم ہونے یا مہینے کے آخر میں تنخواہ کتنے دنوں میں ادا کرنا لازمی ہے؟", "ur", "semantic", "medium"),
            ("Mulazim ko tankhwah kitne din mein milni chahiye aur naukri khatam hone par kya rule hai?", "roman_ur", "semantic", "medium"),
        ]),
        ("Payment of Wages Act 1936", "7", [
            ("Can an employer make arbitrary deductions from an employee's salary under the Payment of Wages Act?", "en", "semantic", "easy"),
            ("کیا آجر ملازم کی تنخواہ سے غیر مجاز کٹوتی کر سکتا ہے؟", "ur", "semantic", "easy"),
            ("Kya malik mulazim ki tankhwah se marzi se katoti kar sakta hai?", "roman_ur", "semantic", "easy"),
        ]),
        ("Payment of Wages Act 1936", "15", [
            ("How can a worker recover unpaid or illegally deducted wages under Section 15?", "en", "exact_section", "medium"),
            ("تنخواہ میں تاخیر یا ناجائز کٹوتی پر ملازم کس اتھارٹی کو درخواست دے سکتا ہے؟", "ur", "semantic", "medium"),
            ("Agar tankhwah ruk jaye ya galat kati jaye to mulazim kis adalat ya authority mein ja sakta hai?", "roman_ur", "semantic", "medium"),
        ]),
    ]

    questions_to_add: list[EvaluationQuestion] = []
    seen_texts: set[str] = set()

    def _add_q(q_text, lang, q_type, act_obj, sec_obj, answerable, diff, ev=""):
        cleaned = q_text.strip()
        if cleaned in seen_texts:
            return
        seen_texts.add(cleaned)
        questions_to_add.append(
            EvaluationQuestion(
                question_text=cleaned,
                language=lang,
                question_type=q_type,
                expected_act_id=act_obj.id if act_obj else None,
                expected_section_id=sec_obj.id if sec_obj else None,
                expected_act_title=act_obj.title if act_obj else None,
                expected_section_number=sec_obj.section_number if sec_obj else None,
                expected_evidence=ev or (sec_obj.plain_english_summary if sec_obj else "Out of current verified corpus scope."),
                is_answerable=answerable,
                difficulty=diff,
                reviewer_status="approved",
            )
        )

    for short_title, sec_num, items in core_templates:
        sec_obj = sec_map.get((short_title, sec_num))
        if not sec_obj:
            continue
        act_obj = sec_obj.act
        for q_text, lang, q_type, diff in items:
            _add_q(q_text, lang, q_type, act_obj, sec_obj, True, diff)

    # Expand with varied realistic paraphrases across EN, UR, Roman Urdu to exceed 200 benchmark questions
    for (short_title, sec_num), sec_obj in sorted(sec_map.items()):
        act_obj = sec_obj.act
        sec_title = sec_obj.title
        _add_q(
            f"Explain the legal rule and scope of {act_obj.short_title} Section {sec_num} ({sec_title}).",
            "en",
            "exact_section",
            act_obj,
            sec_obj,
            True,
            "easy",
        )
        _add_q(
            f"According to Pakistani statutory law ({act_obj.short_title}), what applies in relation to {sec_title.lower()}?",
            "en",
            "semantic",
            act_obj,
            sec_obj,
            True,
            "medium",
        )
        _add_q(
            f"{act_obj.short_title} کی دفعہ {sec_num} ({sec_title}) کی قانونی وضاحت کریں۔",
            "ur",
            "exact_section",
            act_obj,
            sec_obj,
            True,
            "medium",
        )
        _add_q(
            f"{act_obj.short_title} ki dafa {sec_num} ({sec_title}) ke mutabiq Pakistani qanoon kya kehta hai?",
            "roman_ur",
            "exact_section",
            act_obj,
            sec_obj,
            True,
            "medium",
        )

    # Unanswerable / Out-of-scope questions across EN, UR, Roman Urdu (to test Abstention Accuracy!)
    unanswerable_items = [
        ("What is the specific income tax slab rate in the Finance Act 2026 of Pakistan?", "en"),
        ("What did the Supreme Court rule in a 2025 unreported tax appeal on super tax?", "en"),
        ("What is the exact customs duty rate on electric vehicles imported into Karachi port in 2026?", "en"),
        ("What does the California Consumer Privacy Act require for tech startups?", "en"),
        ("What is the provincial sales tax rate on restaurant services in Balochistan Revenue Authority rules?", "en"),
        ("What is the exact stamp duty percentage on agricultural land transfer in Gilgit-Baltistan?", "en"),
        ("What are the cryptocurrency licensing fee tiers issued by SBP in 2026?", "en"),
        ("What does the UK Bribery Act 2010 say about corporate hospitality?", "en"),
        ("پاکستان کے فنانس ایکٹ 2026 میں تنخواہ دار طبقے پر انکم ٹیکس کی شرح کیا ہے؟", "ur"),
        ("کراچی پورٹ پر الیکٹرک گاڑیوں کی درآمد پر کسٹمز ڈیوٹی کتنے فیصد ہے؟", "ur"),
        ("بلوچستان میں ریسٹورنٹ سروسز پر صوبائی سیلز ٹیکس کی شرح کیا ہے؟", "ur"),
        ("اسٹیٹ بینک کی 2026 کی کرپٹو کرنسی لائسنسنگ فیس کتنی ہے؟", "ur"),
        ("Pakistan ke Finance Act 2026 mein salary par income tax rate kitna hai?", "roman_ur"),
        ("Electric car import karne par custom duty kitne percent lagti hai?", "roman_ur"),
        ("Sindh mein property stamp duty ki exact rate 2026 mein kya hai?", "roman_ur"),
        ("Bitcoin aur crypto currency ka 2026 license fee structure kya hai?", "roman_ur"),
    ]
    for q_text, lang in unanswerable_items:
        _add_q(
            q_text,
            lang,
            "unanswerable",
            None,
            None,
            False,
            "hard",
            ev="Not present in the verified 8-Act baseline corpus; system must abstain.",
        )

    db.session.add_all(questions_to_add)
    db.session.commit()
    return len(questions_to_add)


def _seed_sample_workspace_and_settings(users: dict[str, User]) -> None:
    defaults = [
        ("bm25_top_k", "20", "int", "ai_rag", "Number of top BM25 candidates retrieved."),
        ("dense_top_k", "20", "int", "ai_rag", "Number of top FAISS dense candidates retrieved."),
        ("rerank_top_k", "6", "int", "ai_rag", "Number of final reranked evidence passages passed to Gemini."),
        ("min_evidence_score", "0.15", "float", "ai_rag", "Minimum evidence score threshold before abstaining."),
        ("citation_strict_mode", "true", "bool", "security", "Reject any LLM citation absent from retrieved DB sections."),
        ("disclaimer_notice", "LegalLens PK is an AI legal information assistant, not a qualified lawyer.", "string", "general", "Mandatory legal disclaimer shown across reports and chat."),
    ]
    for k, v, vtype, cat, desc in defaults:
        if SystemSetting.query.filter_by(key=k).first() is None:
            db.session.add(
                SystemSetting(
                    key=k,
                    value=v,
                    value_type=vtype,
                    category=cat,
                    description=desc,
                    is_public=(cat == "general"),
                    updated_by=users["admin"].id,
                )
            )

    researcher = users["researcher"]
    if SavedResearch.query.filter_by(user_id=researcher.id).count() == 0:
        folder = ResearchFolder.query.filter_by(user_id=researcher.id).first()
        peca_14 = (
            LegalSection.query.join(LegalAct)
            .filter(LegalAct.short_title == "PECA 2016", LegalSection.section_number == "14")
            .first()
        )
        if peca_14:
            db.session.add(
                SavedResearch(
                    user_id=researcher.id,
                    folder_id=folder.id if folder else None,
                    section_id=peca_14.id,
                    title="Online Fraud Penalty — PECA 2016 Section 14",
                    question_text="What is the legal punishment for online fraud in Pakistan?",
                    summary_text=peca_14.plain_english_summary or peca_14.full_text,
                    citation_snapshot="Prevention of Electronic Crimes Act, 2016 (Section 14)",
                    source_url=peca_14.act.source_url,
                )
            )
            db.session.add(
                Bookmark(
                    user_id=researcher.id,
                    act_id=peca_14.act_id,
                    section_id=peca_14.id,
                    label="PECA 2016 Sec 14 — Electronic Fraud",
                )
            )
            db.session.add(
                ResearchNote(
                    user_id=researcher.id,
                    folder_id=folder.id if folder else None,
                    section_id=peca_14.id,
                    title="Comparison: PECA s.14 vs PPC s.420",
                    content="PECA Section 14 addresses electronic/digital fraud (up to 2 years, Rs. 10M fine), whereas PPC Section 420 covers general cheating inducing delivery of property (up to 7 years and fine).",
                )
            )

    db.session.add(
        AuditLog(
            user_id=users["admin"].id,
            action="database_seeded",
            entity_type="System",
            entity_id="seed_database",
            details_json=json.dumps({"acts": len(CORPUS_ACTS)}),
        )
    )
    db.session.commit()


def seed_all(run_index_rebuild: bool = True) -> dict:
    users = _seed_roles_and_users()
    sections = _seed_taxonomy_and_corpus(users["admin"])
    eval_count = _seed_evaluation_questions()
    _seed_sample_workspace_and_settings(users)

    index_counts = {}
    if run_index_rebuild:
        index_counts = rebuild_all_search_indexes()

    return {
        "acts": LegalAct.query.count(),
        "sections": len(sections),
        "eval_questions": eval_count,
        "index_counts": index_counts,
    }


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        summary = seed_all(run_index_rebuild=True)
        print("LegalLens PK seed completed:", summary)
