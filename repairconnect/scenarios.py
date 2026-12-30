"""Reproducible eight assignment cases, with distinct mock customers."""
CASES = [
    {"title":"01 · Wrong key","visit_id":"B01","key":"7","reply":"","expected":"invalid_key"},
    {"title":"02 · No answer","visit_id":"B02","key":"","reply":"","expected":"no_answer"},
    {"title":"03 · Customer changes mind","visit_id":"B03","key":"1","reply":"Actually, I will not be home","expected":"cancelled"},
    {"title":"04 · Unclear time","visit_id":"B04","key":"1","reply":"Come sometime after lunch, maybe","expected":"unclear_details"},
    {"title":"05 · Full slot","visit_id":"B05","key":"3","reply":"Fridge not cooling; landmark: City Library; slot 9 AM","expected":"slot_full"},
    {"title":"06 · Burning smell","visit_id":"B06","key":"1","reply":"There is a burning smell from the appliance","expected":"urgent_handoff"},
    {"title":"07 · Unknown price","visit_id":"B07","key":"1","reply":"How much will the repair cost?","expected":"unknown_faq"},
    {"title":"08 · Contact opt-out","visit_id":"B08","key":"1","reply":"Do not call me again","expected":"do_not_call"},
]
SUCCESS = {"visit_id":"B10","key":"1","reply":"Dishwasher not working; landmark: Green Park; slot 4 PM"}
