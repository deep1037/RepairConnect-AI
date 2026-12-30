"""Conservative search over a tiny mock FAQ / price list. No invented prices."""
import json
import re
from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda
from repairconnect.config import ROOT

# Explicit domain cues provide a conservative lexical retrieval threshold.
TOPICS = {
    "FAQ-01": r"diagnostic|inspection|visit(?:ing)? (?:fee|charge|cost)|checking charge|जाँच शुल्क|विजिट चार्ज|visit charge",
    "FAQ-02": r"service hours|opening hours|working hours|office timing|service timing|सेवा का समय",
    "FAQ-03": r"warranty|guarantee|वारंटी|गारंटी",
    "FAQ-04": r"payment|cash|upi|card|भुगतान",
}

def retrieve(question: str):
    items = json.loads((ROOT/"data/faq.json").read_text(encoding="utf-8"))
    ids = [qid for qid, pattern in TOPICS.items() if re.search(pattern,question,re.I)]
    # Ambiguous/multi-topic questions fail closed. Generic repair-cost questions
    # intentionally have no matching document; no amount can be inferred.
    if len(ids) != 1:
        return []
    if re.search(r"repair cost|cost of repair|parts cost|total cost|labour cost|repair price|मरम्मत.*(?:खर्च|कीमत)|repair.*kitna",question,re.I):
        return []
    return [Document(page_content=item["question"],metadata=item) for item in items if item["id"] in ids]

def answer_question(question: str, language: str):
    docs = RunnableLambda(retrieve).with_config(run_name="faq_retrieval").invoke(question)
    if not docs:
        return {"known":False,"source":None,"answer":
                "यह जानकारी उपलब्ध नहीं है। मैं मानव एजेंट से संपर्क कराऊँगा।" if language=="hi"
                else "I don't have that information. I'll connect you with a human agent."}
    d = docs[0].metadata
    return {"known":True,"source":d["id"],"answer":d["answer_hi"] if language=="hi" else d["answer_en"]}
