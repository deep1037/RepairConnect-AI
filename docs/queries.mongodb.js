// Run in mongosh against the mock database.
db = db.getSiblingDB("repairconnect");
db.agent_runs.find({human_handoff: true}, {visit_id:1, outcome:1, reason:1, events:1});
db.agent_runs.findOne({outcome:"urgent_handoff"});
