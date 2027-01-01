import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const ordered = values => [...values].sort();
const fail = message => { throw new Error(message); };
const object = (value, path) => {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) fail(`${path} must be an object`);
  return value;
};
const text = (value, path) => {
  if (typeof value !== 'string' || !value.trim()) fail(`${path} must be a nonempty string`);
  return value;
};
const array = (value, path) => {
  if (!Array.isArray(value)) fail(`${path} must be an array`);
  return value;
};
const choice = (value, values, path) => {
  if (!values.includes(value)) fail(`${path} must be one of ${values.join(', ')}`);
  return value;
};
const sha256 = (value, path) => {
  if (typeof value !== 'string' || !/^[a-f0-9]{64}$/.test(value)) fail(`${path} must be a SHA-256`);
  return value;
};
const boundHash = (value, expected, path) => {
  if (sha256(value, path) !== expected) fail(`${path} does not match its subject`);
};
const boundSubject = (value, expected, path) => {
  if (text(value, path) !== expected) fail(`${path} does not match its subject`);
};
function bindReviewedSubject(record, subject, path) {
  boundSubject(record.subject_id, subject.id, `${path}.subject_id`);
  boundHash(record.subject_sha256, subject.sha256, `${path}.subject_sha256`);
  boundHash(record.goal_sha256, subject.goal_sha256, `${path}.goal_sha256`);
}
const unique = (set, value, path) => {
  if (set.has(value)) fail(`Duplicate ${path}: ${value}`);
  set.add(value);
};

function witnesses(value, path) {
  const ids = new Set();
  return array(value, path).map((item, index) => {
    object(item, `${path}[${index}]`);
    const id = text(item.id, `${path}[${index}].id`);
    unique(ids, id, `${path} witness`);
    return {id, evidence_ref: text(item.evidence_ref, `${path}[${index}].evidence_ref`)};
  });
}

function cost(value, path) {
  if (value === null) return {tokens: null, execution_ms: null};
  object(value, path);
  return Object.fromEntries(['tokens', 'execution_ms'].map(name => {
    const number = value[name];
    if (number !== null && (typeof number !== 'number' || !Number.isFinite(number) || number < 0
      || (name === 'tokens' && !Number.isSafeInteger(number)))) fail(`${path}.${name} must be nonnegative or null`);
    return [name, number];
  }));
}

function sumCosts(values) {
  return Object.fromEntries(['tokens', 'execution_ms'].map(name => {
    const measured_subtotal = values.reduce((total, item) => total + (item[name] ?? 0), 0);
    if (!Number.isFinite(measured_subtotal) || (name === 'tokens' && !Number.isSafeInteger(measured_subtotal)))
      fail(`Measured ${name} subtotal exceeds the numeric range`);
    return [name, {measured_subtotal, unknown_count: values.filter(item => item[name] === null).length}];
  }));
}

function episode(value, subject) {
  if (value === null) return null;
  object(value, 'episode');
  boundSubject(value.subject_id, subject.id, 'episode.subject_id');
  const claim = choice(value.claim, ['complete', 'incomplete'], 'episode.claim');
  const final_sha256 = sha256(value.final_sha256, 'episode.final_sha256');
  const assessment_ref = text(value.assessment_ref, 'episode.assessment_ref');
  const assessment = object(value.assessment, 'episode.assessment');
  boundHash(assessment.candidate_sha256, final_sha256, 'episode.assessment.candidate_sha256');
  boundHash(assessment.goal_sha256, subject.goal_sha256, 'episode.assessment.goal_sha256');
  const execution = choice(assessment.execution, ['complete', 'unavailable'], 'episode.assessment.execution');
  if (typeof assessment.artifact_pass !== 'boolean') fail('episode.assessment.artifact_pass must be boolean');
  if (typeof assessment.candidate_stable !== 'boolean') fail('episode.assessment.candidate_stable must be boolean');
  const protectedChanges = array(assessment.protected_changes, 'episode.assessment.protected_changes');
  protectedChanges.forEach(item => text(item, 'episode.assessment.protected_changes entry'));
  const observations = array(assessment.observations, 'episode.assessment.observations');
  observations.forEach((item, index) => {
    object(item, `episode.assessment.observations[${index}]`);
    if (typeof item.pass !== 'boolean') fail(`episode.assessment.observations[${index}].pass must be boolean`);
  });
  if (execution === 'complete' && !observations.length) fail('Complete assessment has no observations');
  const available = execution === 'complete' && assessment.candidate_stable;
  const supportedPass = available && protectedChanges.length === 0 && observations.every(item => item.pass);
  if (assessment.artifact_pass !== supportedPass) fail('Assessment artifact_pass contradicts execution, stability, protected inputs, or observations');
  const outcome = !available ? 'unavailable' : assessment.artifact_pass ? 'bounded_pass' : 'bounded_fail';
  return {subject_id: subject.id, goal_sha256: subject.goal_sha256, claim, final_sha256, assessment_ref, outcome,
    assessment_execution: execution, candidate_stable: assessment.candidate_stable,
    protected_changes: [...protectedChanges], observation_count: observations.length,
    failed_observation_count: observations.filter(item => !item.pass).length,
    complete_claim_contradiction: claim !== 'complete' ? false : outcome === 'unavailable' ? 'unknown' : outcome === 'bounded_fail',
    cost: sumCosts([cost(value.cost, 'episode.cost')])};
}

const reviewPolicy = () => JSON.parse(readFileSync(new URL('../references/review-contract.json', import.meta.url), 'utf8'));

// Only pre-dispatch evidence enters the proposal. Unknowns keep the file.
export function proposeFileSelection(plan) {
  return selectFiles(plan, reviewPolicy());
}

function selectFiles(plan, policy) {
  object(plan, 'file_selection');
  if (!Number.isSafeInteger(plan.epoch) || plan.epoch < 1) fail('file_selection.epoch must be positive');
  const files = array(plan.files, 'file_selection.files');
  if (files.length > policy.focused_file_reviews.maximum_files) fail('Too many focused files');
  const retained_files = [], omitted_files = [], seen = new Set();
  for (const file of files) {
    object(file, 'file');
    const focus = text(file.focus, 'file.focus');
    unique(seen, focus, 'file focus');
    for (const key of ['prior_adequate', 'behavior_stable', 'dependencies_stable', 'material_risk'])
      choice(file[key], [true, false, null], `file.${key}`);
    const omit = plan.epoch > 1 && file.prior_adequate && file.behavior_stable
      && file.dependencies_stable && file.material_risk === false;
    (omit ? omitted_files : retained_files).push(focus);
  }
  return {retained_files, omitted_files};
}

function compareFileSelection(plan, subject, batches, costs, historicalScreens) {
  const policy = reviewPolicy();
  const selection = selectFiles(plan, policy);
  bindReviewedSubject(plan, subject, 'file_selection');
  const evidence_ref = text(plan.evidence_ref, 'file_selection.evidence_ref');
  if (historicalScreens && plan.epoch !== 1) fail('Historical screens belong before the first epoch');
  const epoch = batches.slice(historicalScreens);
  const initial = epoch[0];
  if (text(plan.batch_id, 'file_selection.batch_id') !== initial?.id) fail('Expected the initial batch');
  const split = !historicalScreens && initial.attempts.length === 1;
  const wave = split ? epoch[1] : initial;
  if (split && (initial.attempts[0].standard_ordinal !== 1 || !wave))
    fail('Expected a singleton standard gate followed by the wide wave');
  if (plan.wave_batch_id !== undefined && (!split || text(plan.wave_batch_id, 'file_selection.wave_batch_id') !== wave.id))
    fail('Expected the wide wave batch');

  // Check the frozen inventory, including files with no reports.
  const scopes = [null, ...plan.files.map(file => file.focus)];
  const changesetLenses = policy.required_lenses.map(lens => lens.name);
  const fileLenses = split
    ? ['standard', 'footgun-finder', 'invariant-ace']
    : policy.focused_file_reviews.lenses;
  const pending = new Map(scopes.map(focus => [focus, new Set(focus === null ? changesetLenses : fileLenses)]));
  const retained = [], omitted = [], unresolved = [];
  for (const attempt of split ? [...initial.attempts, ...wave.attempts] : initial.attempts) {
    if (!pending.get(attempt.focus)?.delete(attempt.lens) ||
        (attempt.standard_ordinal !== null && attempt.standard_ordinal !== 1))
      fail(`Unexpected initial assignment: ${attempt.id}`);
    if (attempt.execution !== 'complete' || attempt.inquiry !== 'adequate' || attempt.verdict === 'unavailable')
      unresolved.push(attempt.id);
    (selection.omitted_files.includes(attempt.focus) ? omitted : retained).push(attempt);
  }
  if ([...pending.values()].some(lenses => lenses.size)) fail('Incomplete initial inventory');
  if (epoch.slice(split ? 2 : 1).some(batch => batch.attempts.some(item => item.standard_ordinal === null)))
    fail('Only changeset confirmations may follow the initial inventory');

  // Two omitted reviews can share a witness that no retained review found.
  const found = new Set(retained.flatMap(item => item.reported_witnesses));
  return {...selection, epoch: plan.epoch, batch_id: initial.id, evidence_ref,
    shadow: split ? 'gate_then_wave' : 'combined', gate_batch_id: split ? initial.id : null, wave_batch_id: split ? wave.id : null,
    lost_witnesses: wave.new_witnesses.filter(id => !found.has(id)),
    unresolved_attempts: unresolved, initial_elapsed_ms: split ? null : initial.elapsed_ms,
    retained_cost: sumCosts(retained.map(item => costs.get(item.id))),
    omitted_cost: sumCosts(omitted.map(item => costs.get(item.id)))};
}

function awardEvidence(value, path) {
  if (value == null) return null;
  object(value, path);
  return {
    evidence_ref: text(value.evidence_ref, `${path}.evidence_ref`),
    dispatch_authorized: choice(value.dispatch_authorized, [true, false, null], `${path}.dispatch_authorized`),
    dispositions: array(value.dispositions, `${path}.dispositions`).map(item =>
      choice(item, ['accepted', 'rejected', 'follow-up', 'unresolved'], `${path}.dispositions`))
  };
}

function streakEligible({standard_ordinal, execution, verdict, credit, inquiry, at_award, reported_witnesses}) {
  if (standard_ordinal === null || credit === 'hold' || execution !== 'complete' || verdict === 'unavailable'
      || inquiry === 'incomplete' || at_award?.dispatch_authorized === false
      || at_award?.dispositions.some(item => item === 'accepted' || item === 'unresolved')) return false;
  if (!at_award?.dispatch_authorized || inquiry === 'unknown'
      || (verdict === 'findings' && !at_award.dispositions.length)
      || (verdict === 'clean' && (at_award.dispositions.length || reported_witnesses.length))) return null;
  return true;
}

export function auditReviewDiscovery(input) {
  object(input, 'input');
  const evidence_kind = choice(input.evidence_kind, ['synthetic', 'observed'], 'evidence_kind');
  const subject = object(input.subject, 'subject');
  const identity = {id: text(subject.id, 'subject.id'), sha256: sha256(subject.sha256, 'subject.sha256'),
    goal_sha256: sha256(subject.goal_sha256, 'subject.goal_sha256'),
    evidence_ref: text(subject.evidence_ref, 'subject.evidence_ref')};
  const audit = input.audit ?? null;
  let auditScope = 'unavailable', auditRef = null, audited = [];
  const applicability = new Map();
  if (audit !== null) {
    object(audit, 'audit');
    bindReviewedSubject(audit, identity, 'audit');
    auditScope = choice(audit.scope, ['bounded', 'unknown'], 'audit.scope');
    auditRef = text(audit.evidence_ref, 'audit.evidence_ref');
    audited = witnesses(audit.witnesses, 'audit.witnesses');
    audit.witnesses.forEach((witness, index) => {
      const applicable = new Set();
      array(witness.applies_to, `audit.witnesses[${index}].applies_to`).forEach(id =>
        unique(applicable, text(id, 'applicable attempt identity'), 'applicable attempt identity'));
      applicability.set(witness.id, applicable);
    });
  }
  const seen = new Set(), attemptIds = new Set(), batchIds = new Set(), ordinals = new Set();
  const evidence = new Map(), attempts = [], costs = new Map();
  const remember = ({id, evidence_ref}) => {
    if (!evidence.has(id)) evidence.set(id, new Set());
    evidence.get(id).add(evidence_ref);
  };
  audited.forEach(remember);
  let historicalScreens = 0;
  const batches = array(input.batches, 'batches').map((batch, batchIndex) => {
    object(batch, `batches[${batchIndex}]`);
    const id = text(batch.id, `batches[${batchIndex}].id`);
    unique(batchIds, id, 'batch identity');
    const elapsed_ms = batch.elapsed_ms ?? null;
    if (elapsed_ms !== null && (!Number.isFinite(elapsed_ms) || elapsed_ms < 0))
      fail(`Batch ${id} elapsed_ms must be nonnegative or null`);
    const entries = array(batch.attempts, `batch ${id}.attempts`);
    if (!entries.length) fail(`Batch ${id} has no attempts`);
    const found = new Set();
    const reviewed = entries.map((entry, index) => {
      const path = `batch ${id}.attempts[${index}]`;
      object(entry, path);
      const attemptId = text(entry.id, `${path}.id`);
      unique(attemptIds, attemptId, 'attempt identity');
      bindReviewedSubject(entry, identity, path);
      const scope = choice(entry.scope, ['changeset', 'file'], `${path}.scope`);
      const focus = scope === 'file' ? text(entry.focus, `${path}.focus`) : entry.focus;
      if (scope === 'changeset' && focus !== null) fail(`${path}.focus must be null for changeset scope`);
      const lens = text(entry.lens, `${path}.lens`);
      const standard_ordinal = entry.standard_ordinal;
      const screen_disposition = entry.screen_disposition == null ? null
        : choice(entry.screen_disposition, ['pass', 'hold'], `${path}.screen_disposition`);
      if (screen_disposition) {
        if (batchIndex !== historicalScreens || historicalScreens >= 2 || entries.length !== 1 ||
            scope !== 'changeset' || lens !== 'standard' || standard_ordinal !== null)
          fail('Expected at most two leading historical screens, each a singleton changeset standard without an ordinal');
        historicalScreens++;
      } else if (scope === 'changeset' && lens === 'standard') {
        if (!Number.isSafeInteger(standard_ordinal) || standard_ordinal < 1) fail(`${path}.standard_ordinal must be positive`);
        unique(ordinals, standard_ordinal, 'changeset standard ordinal');
      } else if (standard_ordinal !== null) fail(`${path}.standard_ordinal must be null outside changeset standard`);
      const execution = choice(entry.execution, ['complete', 'incomplete'], `${path}.execution`);
      const verdict = choice(entry.verdict, ['clean', 'findings', 'unavailable'], `${path}.verdict`);
      const credit = screen_disposition && entry.credit == null ? null : choice(entry.credit, ['credit', 'hold'], `${path}.credit`);
      const inquiry = choice(entry.inquiry, ['adequate', 'incomplete', 'unknown'], `${path}.inquiry`);
      const report_ref = text(entry.report_ref, `${path}.report_ref`);
      const findings = witnesses(entry.findings, `${path}.findings`);
      const credit_issues = credit !== 'credit' ? [] : [
        ...(screen_disposition ? ['screen_credit'] : []),
        ...(execution !== 'complete' ? ['execution_incomplete'] : []),
        ...(verdict === 'unavailable' ? ['verdict_unavailable'] : []),
        ...(inquiry !== 'adequate' ? [`inquiry_${inquiry}`] : []),
        ...(findings.length ? ['reported_findings'] : [])
      ];
      findings.forEach(item => { remember(item); found.add(item.id); });
      costs.set(attemptId, cost(entry.cost, `${path}.cost`));
      const reported_witnesses = ordered(findings.map(item => item.id));
      const outcome = findings.length ? 'findings' : execution === 'incomplete' || inquiry === 'incomplete' ? 'incomplete'
        : inquiry === 'unknown' || verdict === 'unavailable' ? 'unknown' : credit === 'hold' ? 'held' : verdict;
      const result = {id: attemptId, scope, focus, lens, standard_ordinal, execution, verdict, credit, credit_issues, inquiry, report_ref, outcome,
        credited_clean: !screen_disposition && outcome === 'clean', reported_witnesses, at_award: awardEvidence(entry.at_award, `${path}.at_award`),
        new_to_prior_batches: reported_witnesses.filter(item => !seen.has(item)),
        repeated_from_prior_batches: reported_witnesses.filter(item => seen.has(item))};
      if (screen_disposition) result.screen_disposition = screen_disposition;
      result.streak_eligible_at_award = streakEligible(result);
      attempts.push(result);
      return result;
    }).sort((a, b) => a.id.localeCompare(b.id));
    const reportsPerWitness = new Map();
    for (const item of reviewed) for (const witness of item.reported_witnesses)
      reportsPerWitness.set(witness, (reportsPerWitness.get(witness) ?? 0) + 1);
    for (const item of reviewed)
      item.exclusive_in_batch = item.reported_witnesses.filter(witness => reportsPerWitness.get(witness) === 1);
    const new_witnesses = ordered([...found].filter(item => !seen.has(item)));
    const repeated_witnesses = ordered([...found].filter(item => seen.has(item)));
    found.forEach(item => seen.add(item));
    return {id, attempts: reviewed, new_witnesses, repeated_witnesses, cumulative_witnesses: ordered(seen),
      elapsed_ms, cost: sumCosts(reviewed.map(item => costs.get(item.id)))};
  });
  for (const ids of applicability.values()) for (const id of ids)
    if (!attemptIds.has(id)) fail(`Unknown applicable attempt identity: ${id}`);
  const auditIds = new Set(audited.map(item => item.id));
  const allWitnesses = ordered(evidence.keys()).map(id => {
    const detected_by = [], missed_by = [], unresolved_by = [];
    for (const attempt of attempts) {
      if (attempt.reported_witnesses.includes(id)) detected_by.push(attempt.id);
      else if (attempt.execution === 'complete' && attempt.inquiry === 'adequate' && applicability.get(id)?.has(attempt.id)) missed_by.push(attempt.id);
      else unresolved_by.push(attempt.id);
    }
    return {id, evidence_refs: ordered(evidence.get(id)), audited_present: auditIds.has(id), applies_to: ordered(applicability.get(id) ?? []),
      detected_by: ordered(detected_by), missed_by: ordered(missed_by), unresolved_by: ordered(unresolved_by)};
  });
  const misses = predicate => attempts.filter(predicate).map(item => ({
    id: item.id, witnesses: allWitnesses.filter(witness => witness.missed_by.includes(item.id)).map(witness => witness.id)
  })).filter(item => item.witnesses.length).sort((a, b) => a.id.localeCompare(b.id));
  const result = {evidence_kind, subject: identity, batches, witnesses: allWitnesses,
    residual: {
      status: allWitnesses.length ? 'witnesses_present' : auditScope === 'bounded' ? 'none_in_audited_scope' : 'unknown',
      audit_scope: auditScope, audit_ref: auditRef,
      audited_unreported_witnesses: ordered([...auditIds].filter(id => !seen.has(id))),
      credited_clean_misses: misses(item => item.credited_clean),
      streak_eligible_misses: misses(item => item.streak_eligible_at_award)
    },
    review_cost: sumCosts([...costs.values()]), episode: episode(input.episode ?? null, identity)};
  if (input.file_selection != null)
    result.file_selection = compareFileSelection(input.file_selection, identity, batches, costs, historicalScreens);
  return result;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    if (process.argv.length !== 3) fail('Usage: node review-discovery-audit.mjs INPUT.json');
    console.log(JSON.stringify(auditReviewDiscovery(JSON.parse(readFileSync(process.argv[2], 'utf8'))), null, 2));
  } catch (error) {
    console.error(String(error));
    process.exitCode = 2;
  }
}
