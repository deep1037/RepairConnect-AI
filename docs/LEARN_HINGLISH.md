# Zero to Hero — Hinglish learning guide

## Lesson 1: project start karna
Python 3.12 install kar, ZIP extract kar, setup-windows.bat run kar. Phir start-windows.bat se dashboard khol. Setup ke baad API key ki zaroorat nahi, kyunki offline extractor deterministic hai.

## Lesson 2: Python state aur agents
`repairconnect/graph.py` ka CallState dekh. Yeh ek TypedDict hai jisme key, reply, intent, structured details, agent events aur outcome rehte hain. Har node ek dictionary update return karta hai. LangGraph next node choose karta hai.

Exercise: B01 me key 7 run kar. Audit me check kar ki calling agent se decision agent gaya aur booking cancel nahi hui.

## Lesson 3: JSON extraction
`repairconnect/extraction.py` me Details schema dekho. Pydantic fields validate karta hai. Offline mode patterns se data nikalta hai. Live mode ChatPromptTemplate aur structured output model use karta hai. Missing details ko guess nahi karna.

Exercise: B02 choose karke Hindi text run kar: "समस्या: मशीन घूम नहीं रही; लैंडमार्क: मंदिर; सुबह 9 बजे". JSON me problem, landmark aur 09:00 dekh.

## Lesson 4: RAG
`rag.py` FAQ search karta hai. Diagnostic fee ka answer source FAQ-01 hai. Generic repair cost FAQ me available nahi, isliye unknown_faq + human handoff. Retrieval ke bina unsupported cost invent karna galat hota.

Exercise: B10 reply me "; What is the diagnostic visit fee?" add karke source dekho.

## Lesson 5: PostgreSQL aur MongoDB
SQL schema me schedule ka composite primary key technician/day/slot hai. Isse ek hi technician ko same time par do bookings nahi mil sakti. Transaction me original slot release aur new slot reserve dono commit hote hain, ya dono rollback.
Mongo document me transcript, extracted JSON aur decisions ki list store hoti hai. Outbox pending rahe to baad me idempotent upsert se deliver hota hai.

Exercise: Case 03 me cancellation ke baad waiting list aur schedule compare kar.

## Lesson 6: tests
`python -m pytest -q` run kar. Test Lab me eight mandatory scenarios dekh. `test_concurrency_no_overbooking` me teen simultaneous requests do khaali slots ke liye aati hain: do success, ek slot_full. `test_rollback_on_failure` fake DB exception se schedule unchanged confirm karta hai.

## Lesson 7: final review
Interview se pehle har component ka input/output khud explain kar. `INTERVIEW_PREP.md` ke Q&A practice kar aur ek fresh mock database se demo record kar. Hosted LangSmith traces ke liye tera actual API key chahiye.
