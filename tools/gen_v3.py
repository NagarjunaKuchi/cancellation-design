#!/usr/bin/env python3
"""Generates V3__seed_workflow_config.sql from workflow-v1.json. usage: gen_v3.py <json> <out.sql>"""
import json,sys
d=json.load(open(sys.argv[1])); body=json.dumps(d,separators=(',',':')); assert '$wf$' not in body
open(sys.argv[2],'w').write(f"""-- Seed workflow definition v1 (generated from workflow/workflow-v1.json by tools/build_workflow.py + gen_v3.py).
-- Items flagged "derived": true are working decisions, NOT client-confirmed (see design CL-14).
INSERT INTO cs_workflow_config (version, definition, state, comment, created_by, activated_at)
VALUES (1, $wf$
{body}
$wf$::jsonb, 'ACTIVE', 'Initial definition from BRD v3.0', 'system', now());
""")
