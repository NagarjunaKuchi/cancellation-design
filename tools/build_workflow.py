#!/usr/bin/env python3
"""Builds the seed workflow definition (v1) from the BRD registries.
Output: cancellation-service/src/main/resources/workflow/workflow-v1.json
Items marked "derived": true are not in BRD 8.2 and are working decisions (CL-14), not client-confirmed."""
import json, sys, pathlib

OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "workflow-v1.json")

ROLES = {
  "LEGAL_OFFICER":      {"label": "Legal Officer",               "keycloakRole": "CAN_LEGAL_OFFICER",      "searchAll": True},
  "LEGAL_SUPERVISOR":   {"label": "Legal Office Supervisor",     "keycloakRole": "CAN_LEGAL_SUPERVISOR",   "searchAll": True},
  "DISTRICT_OFFICER":   {"label": "District Officer",            "keycloakRole": "CAN_DISTRICT_OFFICER",   "searchAll": False},
  "EXECUTIVE_DIRECTOR": {"label": "Executive Director",          "keycloakRole": "CAN_EXECUTIVE_DIRECTOR", "searchAll": True},
  "STOPLIST_SUBMITTER": {"label": "Authorised Submitter",        "keycloakRole": "CAN_STOPLIST_SUBMITTER", "searchAll": False},
  "SYSTEM_ADMIN":       {"label": "System Administrator",        "keycloakRole": "CAN_ADMIN",              "searchAll": True},
  "AUDITOR":            {"label": "Auditor (read-only)",         "keycloakRole": "CAN_AUDITOR",            "searchAll": True},
}

# (code, label, description, terminal=closes case, final=no outgoing action expected, brd)
STATUSES = [
 ("STOP_LISTED","Stop-Listed","Initial stop-listing has been submitted.",False,False,"8.1"),
 ("UNDER_REVIEW","Under Review","Awaiting 1st-level review.",False,False,"8.1"),
 ("INTERVIEW_SCHEDULED","Interview Scheduled","Flagged / scheduled for interview.",False,False,"8.1"),
 ("INTERVIEW_PENDING","Interview Pending","Interview case kept pending.",False,False,"8.1"),
 ("NOTICE_ISSUED","Notice Issued","Notice of Intention to Cancel is active.",False,False,"8.1"),
 ("NOTICE_PENDING","Notice Pending","Notice kept pending (+60 days, once).",False,False,"8.1"),
 ("DISTRICT_REVIEW","District Review","Case is with the District Office.",False,False,"8.1"),
 ("DISTRICT_REVIEW_COMPLETED","District Review Completed","District submitted its outcome; awaiting Legal Officer.",False,False,"8.2 only (CF-07)"),
 ("ESCALATED","Escalated","Escalated to the Legal Office Supervisor.",False,False,"8.1"),
 ("CLEARED","Cleared","Concern resolved, notice cleared or application rejected. NIN/AIN not deactivated.",True,True,"8.1"),
 ("CANCELLED","Cancelled","NIN/AIN has been deactivated.",False,False,"8.1"),
 ("AUTO_CANCELLED","Automatically Cancelled","System cancelled after the configured period.",False,False,"8.1"),
 ("REVERSAL_PENDING","Reversal Pending","Reversal request awaiting Executive Director decision.",False,False,"8.1"),
 ("REVERSAL_APPROVED","Reversal Approved","Cancellation reversed and NIN/AIN reactivated.",True,True,"8.1"),
 ("REVERSAL_REJECTED","Reversal Rejected","Reversal rejected; NIN/AIN remains inactive.",False,True,"8.1"),
 ("RE_REGISTRATION_PENDING","Re-registration Pending","Reversal approved; re-registration required, reactivation on hold.",False,False,"8.1 / 6.8"),
]

def F(name,label,typ="text",required=False,**kw):
    d={"name":name,"label":label,"type":typ,"required":required}; d.update(kw); return d

STAGES = [
 {"code":"NOTICE","label":"Notice of Intention to Cancel","timer":{"days":180,"onExpiry":"AUTO_EXPIRY_180","extend":{"days":60,"maxTimes":1}}},
 {"code":"INTERVIEW","label":"Interview","timer":{"days":30,"onExpiry":"AUTO_EXPIRY_30"}},
 {"code":"DISTRICT_REVIEW","label":"District review","unitType":"DISTRICT"},
 {"code":"ESCALATION","label":"Escalation to Supervisor"},
 {"code":"REVERSAL","label":"Reversal of cancellation"},
 {"code":"REJECTION","label":"Rejection"},
 {"code":"CANCELLATION","label":"Cancellation"},
]

OWNER="LEGAL_OWNER"
LO_SUP=["LEGAL_OFFICER","LEGAL_SUPERVISOR"]
G_NOTICE=[{"type":"stageData","stage":"NOTICE","fields":["served"],"message":"Record whether the notice has been served before choosing an action"}]
G_INT=[{"type":"stageData","stage":"INTERVIEW","fields":["notes"],"whenStatusIn":["INTERVIEW_SCHEDULED","INTERVIEW_PENDING"],"message":"Record the interview outcome before choosing an action"}]
ASSIGNEE_OWNER={"strategy":OWNER}

def A(code,label,roles,frm,to,**kw):
    d={"code":code,"label":label,"roles":roles,"from":frm,"to":to}; d.update(kw); return d

ACTIONS=[
 A("REVIEW","Start review",["SYSTEM"],["STOP_LISTED"],"UNDER_REVIEW",system=True,assignee={"strategy":"KEEP"},brd="8.2"),
 A("ISSUE_NOTICE","Issue Notice of Intention to Cancel",LO_SUP,["UNDER_REVIEW","INTERVIEW_SCHEDULED","INTERVIEW_PENDING","DISTRICT_REVIEW_COMPLETED","ESCALATED"],"NOTICE_ISSUED",
   opens="NOTICE",closes=["INTERVIEW","ESCALATION"],assignee=ASSIGNEE_OWNER,notify="NOTICE_ISSUED",guards=G_INT,commentRequired=False,brd="7.2#1; 8.2; 6.4 s9; 6.5 s9; 6.6",
   fields=[F("comment","Comments","longtext")]),
 A("FLAG_INTERVIEW","Flag for Interview",LO_SUP,["UNDER_REVIEW","DISTRICT_REVIEW_COMPLETED","ESCALATED"],"INTERVIEW_SCHEDULED",
   opens="INTERVIEW",closes=["ESCALATION"],assignee=ASSIGNEE_OWNER,notify="INTERVIEW_SCHEDULED",brd="7.2#3; 8.2",
   fields=[F("interviewReason","Reason for interview","ref",True,refType="INTERVIEW_REASON"),F("interviewDate","Interview date","date",False),F("venue","Venue","text",False,maxLength=200),F("comment","Comments","longtext")]),
 A("FORWARD_DISTRICT","Forward to District Office",LO_SUP,["UNDER_REVIEW","ESCALATED"],"DISTRICT_REVIEW",
   opens="DISTRICT_REVIEW",closes=["ESCALATION"],assignee={"strategy":"ROUND_ROBIN","role":"DISTRICT_OFFICER","unitFrom":"unitCode"},brd="7.2#4; 7.3.4; 8.2",
   fields=[F("unitCode","District office","ref",True,refType="UNIT",bind="unit"),F("comment","Comments","longtext")]),
 A("SUBMIT_TO_LEGAL","Submit district outcome",["DISTRICT_OFFICER"],["DISTRICT_REVIEW"],"DISTRICT_REVIEW_COMPLETED",
   closes=["DISTRICT_REVIEW"],assignee=ASSIGNEE_OWNER,documentStage="DISTRICT",commentRequired=True,brd="6.5 s7-8; 8.2",
   fields=[F("comment","Comments / observations","longtext",True)]),
 A("ESCALATE","Escalate to Supervisor",["LEGAL_OFFICER"],["UNDER_REVIEW","DISTRICT_REVIEW_COMPLETED"],"ESCALATED",
   opens="ESCALATION",assignee={"strategy":"ROUND_ROBIN","role":"LEGAL_SUPERVISOR"},brd="7.2#6; 8.2",
   fields=[F("escalationReason","Escalation reason","ref",True,refType="ESCALATION_REASON"),F("comment","Comments","longtext")]),
 A("CANCEL_ALIEN","Cancel Alien Registration (AIN)",LO_SUP,["UNDER_REVIEW","ESCALATED"],"CANCELLED",
   records="CANCELLATION",closes=["ESCALATION"],assignee={"strategy":"KEEP"},hooks=["DEACTIVATE_ID"],notify="CANCELLATION_APPROVED",
   guards=[{"type":"caseField","field":"idType","equals":"AIN","message":"Only AIN (alien) records can use this action"}],derived=True,brd="7.2#2; 7.3.2 (missing from 8.2)",
   fields=[F("cancelReason","Reason","ref",True,refType="ALIEN_CANCEL_REASON"),F("cardSurrender","Card surrendered","ref",True,refType="CARD_SURRENDER"),F("comment","Comments","longtext")]),
 A("CANCEL_DEFECT","Cancel NIN/AIN - Gender Defect",LO_SUP,["UNDER_REVIEW","ESCALATED"],"CANCELLED",
   records="CANCELLATION",closes=["ESCALATION"],assignee={"strategy":"KEEP"},hooks=["DEACTIVATE_ID"],notify="CANCELLATION_APPROVED",brd="7.2#5; 7.3.5; 8.2",
   fields=[F("defectReason","Defect reason","ref",True,refType="DEFECT_REASON"),F("cardSurrender","Card surrendered","ref",True,refType="CARD_SURRENDER"),F("comment","Comments","longtext")]),
 A("REJECT","Reject application",LO_SUP,["UNDER_REVIEW","DISTRICT_REVIEW_COMPLETED","ESCALATED"],"CLEARED",
   records="REJECTION",closes=["ESCALATION"],assignee={"strategy":"KEEP"},notify="CANCELLATION_REJECTED",derived=True,brd="7.2#7; 7.3.7 (missing from 8.2)",
   fields=[F("rejectionReason","Rejection reason","ref",True,refType="REJECTION_REASON"),F("comment","Comments","longtext")]),
 A("RECORD_NOTICE_SERVICE","Record notice service",LO_SUP,["NOTICE_ISSUED","NOTICE_PENDING"],"$SAME",
   writesStage="NOTICE",assignee={"strategy":"KEEP"},brd="6.3 s6-8",
   fields=[F("served","Notice served","boolean",True),
           F("publicationName","Newspaper / publication","text",False,requiredWhen={"field":"served","equals":False},maxLength=200),
           F("publicationDate","Publication date","date",False,requiredWhen={"field":"served","equals":False}),
           F("pageNumber","Page number","text",False,maxLength=20)],
   documentWhen={"field":"served","equals":False,"stage":"NOTICE","categories":["NEWSPAPER_PUBLICATION"]}),
 A("RECORD_INTERVIEW","Record interview outcome",LO_SUP,["INTERVIEW_SCHEDULED","INTERVIEW_PENDING"],"$SAME",
   writesStage="INTERVIEW",assignee={"strategy":"KEEP"},documentStage="INTERVIEW",brd="6.4 s6-8; UI p23",
   fields=[F("appeared","Applicant appeared","boolean",True),F("interviewDate","Date of interview","date",True),F("notes","Interview notes and outcome","longtext",True)]),
 A("KEEP_PENDING_NOTICE","Keep notice pending (+60 days)",LO_SUP,["NOTICE_ISSUED"],"NOTICE_PENDING",
   extendTimer="NOTICE",guards=G_NOTICE,assignee={"strategy":"KEEP"},brd="6.3 s9c; 8.2",fields=[F("comment","Comments","longtext")]),
 A("KEEP_PENDING_INTERVIEW","Keep interview pending",LO_SUP,["INTERVIEW_SCHEDULED"],"INTERVIEW_PENDING",
   guards=G_INT,assignee={"strategy":"KEEP"},brd="6.4 s9c; 8.2 (no extension: BR5)",fields=[F("comment","Comments","longtext")]),
 A("CLEAR_FLAG","Clear interview flag",LO_SUP,["INTERVIEW_SCHEDULED","INTERVIEW_PENDING"],"CLEARED",
   closes=["INTERVIEW"],guards=G_INT,assignee={"strategy":"KEEP"},notify="CANCELLATION_REJECTED",brd="6.4 s9b; 8.2",fields=[F("comment","Comments","longtext")]),
 A("CLEAR_NOTICE","Clear notice",LO_SUP,["NOTICE_ISSUED","NOTICE_PENDING"],"CLEARED",
   closes=["NOTICE"],guards=G_NOTICE,assignee={"strategy":"KEEP"},notify="CANCELLATION_REJECTED",brd="6.3 s9b; 8.2",fields=[F("comment","Comments","longtext")]),
 A("CANCEL_RECORD","Cancel record",LO_SUP,["NOTICE_ISSUED","NOTICE_PENDING"],"CANCELLED",
   closes=["NOTICE"],guards=G_NOTICE,assignee={"strategy":"KEEP"},hooks=["DEACTIVATE_ID"],notify="CANCELLATION_APPROVED",brd="6.3 s9a; 8.2",fields=[F("comment","Comments","longtext")]),
 A("AUTO_EXPIRY_180","Automatic cancellation after notice period",["SYSTEM"],["NOTICE_ISSUED","NOTICE_PENDING"],"AUTO_CANCELLED",
   system=True,closes=["NOTICE"],assignee={"strategy":"KEEP"},hooks=["DEACTIVATE_ID"],notify="AUTO_CANCELLED",brd="6.3 BR5; 8.2"),
 A("AUTO_EXPIRY_30","Interview window elapsed - move to Notice",["SYSTEM"],["INTERVIEW_SCHEDULED","INTERVIEW_PENDING"],"NOTICE_ISSUED",
   system=True,opens="NOTICE",closes=["INTERVIEW"],assignee=ASSIGNEE_OWNER,notify="NOTICE_ISSUED",derived=True,brd="6.4 BR6 (working decision AS-07)"),
 A("REQUEST_REVERSAL","Request reversal of cancellation",["LEGAL_OFFICER"],["CANCELLED","AUTO_CANCELLED"],"REVERSAL_PENDING",
   opens="REVERSAL",assignedOnly=False,assignee={"strategy":"ROUND_ROBIN","role":"EXECUTIVE_DIRECTOR"},documentStage="REVERSAL",notify="REVERSAL_SUBMITTED",commentRequired=True,brd="6.7 s6-10; 8.2",
   fields=[F("reversalReason","Reason for reversal","ref",True,refType="REVERSAL_REASON"),F("reRegistrationRequired","Re-registration required","boolean",True),F("comment","Comments","longtext",True)]),
 A("ED_APPROVE","Approve reversal",["EXECUTIVE_DIRECTOR"],["REVERSAL_PENDING"],"REVERSAL_APPROVED",
   closes=["REVERSAL"],assignee={"strategy":"KEEP"},hooks=["REACTIVATE_ID"],notify="REVERSAL_APPROVED",
   guards=[{"type":"stageData","stage":"REVERSAL","field":"reRegistrationRequired","equals":False,"message":"Re-registration is required for this request - use 'Approve with re-registration'"}],brd="6.7 s11-13; 8.2",fields=[F("comment","Comments","longtext")]),
 A("ED_APPROVE_REREG","Approve reversal - re-registration required",["EXECUTIVE_DIRECTOR"],["REVERSAL_PENDING"],"RE_REGISTRATION_PENDING",
   closes=["REVERSAL"],assignee={"strategy":"KEEP"},notify="REVERSAL_APPROVED",
   guards=[{"type":"stageData","stage":"REVERSAL","field":"reRegistrationRequired","equals":True,"message":"Re-registration was not requested for this reversal"}],brd="6.7 s13a; 8.2",fields=[F("comment","Comments","longtext")]),
 A("ED_REJECT","Reject reversal",["EXECUTIVE_DIRECTOR"],["REVERSAL_PENDING"],"REVERSAL_REJECTED",
   closes=["REVERSAL"],assignee={"strategy":"KEEP"},notify="REVERSAL_REJECTED",commentRequired=True,brd="6.7 Result 4; 8.2",fields=[F("comment","Comments","longtext",True)]),
 A("REREG_APPROVED","Re-registration approved",["SYSTEM"],["RE_REGISTRATION_PENDING"],"REVERSAL_APPROVED",
   system=True,assignee={"strategy":"KEEP"},hooks=["REACTIVATE_ID"],notify="REREG_APPROVED",brd="6.8 Outcome; 8.2"),
 A("REREG_REJECTED","Re-registration rejected",["SYSTEM"],["RE_REGISTRATION_PENDING"],"$SAME",
   system=True,assignee={"strategy":"KEEP"},notify="REREG_REJECTED",derived=True,brd="6.8 (outcome after rejection not defined - CL)"),
 A("ADMIN_REASSIGN","Reassign case",["SYSTEM_ADMIN"],["*"],"$SAME",
   builtin="REASSIGN",assignedOnly=False,commentRequired=True,derived=True,brd="Derived (CL-23 admin)",
   fields=[F("assigneeId","Assign to (user id)","text",True),F("comment","Reason","longtext",True)]),
]

QUEUES=[
 {"code":"REVIEW","label":"Applications for Review","statuses":["UNDER_REVIEW","DISTRICT_REVIEW_COMPLETED"],"roles":["LEGAL_OFFICER"],"scope":"ASSIGNED"},
 {"code":"INTERVIEW","label":"Flagged for Interview","statuses":["INTERVIEW_SCHEDULED","INTERVIEW_PENDING"],"roles":["LEGAL_OFFICER"],"scope":"ASSIGNED"},
 {"code":"NOTICE","label":"Notice Sent to Cancel","statuses":["NOTICE_ISSUED","NOTICE_PENDING"],"roles":["LEGAL_OFFICER"],"scope":"ASSIGNED"},
 {"code":"DISTRICT","label":"Sent to District","statuses":["DISTRICT_REVIEW"],"roles":["DISTRICT_OFFICER"],"scope":"ASSIGNED"},
 {"code":"DISTRICT_REFERRED","label":"My district referrals","statuses":["DISTRICT_REVIEW"],"roles":["LEGAL_OFFICER"],"scope":"OWNED"},
 {"code":"ESCALATED","label":"Escalated Applications","statuses":["ESCALATED"],"roles":["LEGAL_SUPERVISOR"],"scope":"ASSIGNED"},
 {"code":"REVERSAL_ELIGIBLE","label":"Cancelled records (reversal)","statuses":["CANCELLED","AUTO_CANCELLED"],"roles":["LEGAL_OFFICER"],"scope":"ALL"},
 {"code":"REVERSAL_DECISION","label":"Reversal requests","statuses":["REVERSAL_PENDING"],"roles":["EXECUTIVE_DIRECTOR"],"scope":"ASSIGNED"},
 {"code":"REVERSAL_TRACK","label":"Reversal tracking","statuses":["REVERSAL_PENDING","RE_REGISTRATION_PENDING","REVERSAL_APPROVED","REVERSAL_REJECTED"],"roles":["LEGAL_OFFICER","EXECUTIVE_DIRECTOR"],"scope":"ALL"},
 {"code":"ALL","label":"All cases","statuses":[],"roles":["SYSTEM_ADMIN","AUDITOR","LEGAL_SUPERVISOR"],"scope":"ALL"},
 {"code":"SUBMITTED","label":"My submissions","statuses":[],"roles":["STOPLIST_SUBMITTER","LEGAL_OFFICER"],"scope":"REPORTER"},
]

definition = {
 "name":"NIRA Cancellation workflow",
 "roles":ROLES,
 "intake":{"roles":["STOPLIST_SUBMITTER","LEGAL_OFFICER"],"initialStatus":"STOP_LISTED","autoAction":"REVIEW",
           "assignee":{"strategy":"ROUND_ROBIN","role":"LEGAL_OFFICER","excludeReporter":True},"hooks":["SET_STOPLISTED","SEND_STATUS_MA"],"notify":"STOP_LIST_SUBMITTED","documentStage":"SUBMISSION"},
 "statuses":[{"code":c,"label":l,"description":d,"terminal":t,"final":f,"brd":b} for c,l,d,t,f,b in STATUSES],
 "stages":STAGES,
 "actions":ACTIONS,
 "queues":QUEUES,
}
OUT.write_text(json.dumps(definition,indent=2)+"\n")
print(f"wrote {OUT}: {len(STATUSES)} statuses, {len(ACTIONS)} actions, {sum(len(a['from']) for a in ACTIONS if a['from']!=['*'])} from-status transitions, {len(QUEUES)} queues")
