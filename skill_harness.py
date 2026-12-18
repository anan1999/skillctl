"""Data-only harness bindings and inspection of local agentctl run evidence."""
import re

from harness_v1 import fingerprints, identifier, profile, read_json
from skillctl import AGENTS


def harness(path):
    text = str(path).replace('\\', '/').rstrip('/').lower()
    if text.endswith('/.codex/skills'):
        return 'codex'
    for name, entry in AGENTS.items():
        if any(text.endswith('/' + entry[scope]) for scope in ('user', 'project')):
            return name
    return None


def bindings(raw, targets):
    if not isinstance(raw, dict) or set(raw) - set(targets):
        raise ValueError('Harness bindings must refer to configured targets')
    return {label: identifier(value) for label, value in raw.items()}


def registry(path):
    data = {'schema': 'skillctl.harnesses.v1', 'builtins': AGENTS, 'adapter': None}
    if path:
        config = profile(read_json(path))
        data['adapter'] = {key: config[key] for key in ('id', 'synthetic', 'capabilities')}
    return data


def evidence(plan, catalog, expected):
    """Show adapter claims alongside current hashes. Never add them to observed session reads."""
    if (not expected or plan.get('harness') != expected or type(plan.get('synthetic')) is not bool
            or not isinstance(plan.get('id'), str) or not re.fullmatch('[a-f0-9]{32}', plan['id'])
            or not isinstance(plan.get('agents'), list) or not plan['agents']):
        raise ValueError('Expected a v1 execution plan for the configured harness')
    selected = fingerprints(plan.get('skills'))
    names = {s['name'] for s in selected}
    installed = {s['name']: s['sha256'] for s in catalog['skills']}
    roles = []
    jobs = set()
    for agent in plan['agents']:
        if not isinstance(agent, dict) or not isinstance(agent.get('execution'), dict):
            raise ValueError('Missing role execution')
        execution = agent['execution']
        claim = execution.get('adapter_result')
        if claim is not None:
            if (not isinstance(claim, dict) or claim.get('schema') != 'agentctl.result.v1'
                    or claim.get('harness') != expected or claim.get('synthetic') is not plan['synthetic']
                    or not isinstance(claim.get('job_id'), str)
                    or not re.fullmatch('[0-9a-f]{32}', claim['job_id']) or claim['job_id'] in jobs
                    or claim.get('status') not in ('completed', 'failed')):
                raise ValueError('Invalid role evidence')
            jobs.add(claim['job_id'])
        reads = claim.get('skills_read') if claim else None
        if reads is not None and (not isinstance(reads, list)
                or any(not isinstance(n, str) or n not in names for n in reads)
                or len(set(reads)) != len(reads)):
            raise ValueError('Invalid reported skill reads')
        role = agent.get('role')
        if (not isinstance(role, str) or not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}', role)
                or execution.get('status') not in ('succeeded', 'failed', 'skipped')):
            raise ValueError('Expected a finished role')
        roles.append({'role': role, 'status': execution['status'],
                      'reported_reads': reads})
    return {'schema': 'skillctl.evidence.v1', 'plan_id': plan['id'], 'harness': expected,
            'synthetic': plan['synthetic'], 'roles': roles,
            'skills': [dict(s, installed_match=(installed[s['name']] == s['sha256']
                       if s['name'] in installed else None)) for s in selected],
            'scope': 'Adapter claims only. Matching hashes do not verify runtime loading or task quality.'}


def check_dispatch(path, expected=None):
    from budget_report import validate
    row = validate(read_json(path))
    if expected is not None and row['harness'] != expected:
        raise ValueError('Dispatch conflicts with the selected target')
    return dict(schema='skillctl.dispatch.v1', ok=row['status'] != 'stopped',
                dispatch_id=row['id'], harness=row['harness'], source=row['source'],
                status=row['status'], reason=row['reason'], reserved_cents=row['reserved_cents'],
                input_tokens=row['input_tokens'], output_tokens=row['output_tokens'],
                binding_checked=expected is not None,
                scope='Route evidence only. No proof of payment source, skill loading or answer quality.')
