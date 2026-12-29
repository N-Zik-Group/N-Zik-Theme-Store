const positiveId = value => Number.isSafeInteger(value) && value > 0;
const sameLogin = (left, right) => typeof left === 'string' && left.length > 0 &&
  typeof right === 'string' && left.toLowerCase() === right.toLowerCase();

async function isMaintainer(github, repo, actor) {
  if (actor?.type !== 'User' || !positiveId(actor.id) || !actor.login) return false;
  const { data } = await github.rest.repos.getCollaboratorPermissionLevel({ ...repo, username: actor.login });
  return data.user?.id === actor.id && sameLogin(data.user.login, actor.login) &&
    ['admin', 'maintain', 'write'].includes(data.permission);
}

async function verifiedLabels(github, context, names, expected, choices = names) {
  const { pull_request: pull, sender, label } = context.payload;
  const cutoff = Date.parse(pull.updated_at);
  if (!Number.isFinite(cutoff) || !names.includes(label.name) || !sameLogin(context.actor, sender.login)) return null;
  const events = await github.paginate(github.rest.issues.listEvents, {
    ...context.repo, issue_number: pull.number, per_page: 100,
  });
  const selected = new Map();
  const ambiguous = new Set();
  for (const event of events) {
    if (['closed', 'reopened', 'converted_to_draft', 'base_ref_changed', 'head_ref_force_pushed'].includes(event.event)) {
      selected.clear();
      ambiguous.clear();
    }
    const name = event.label?.name;
    if (!choices.includes(name) || !['labeled', 'unlabeled'].includes(event.event)) continue;
    // The payload has no timeline event ID. A later reapplication cannot authorize a queued run.
    if (!positiveId(event.id) || !(Date.parse(event.created_at) <= cutoff)) return null;
    if (selected.get(name)?.created_at === event.created_at) ambiguous.add(name);
    else ambiguous.delete(name);
    selected.set(name, event);
  }
  for (const [name, event] of selected) {
    if (event.event === 'labeled' && !names.includes(name)) return null;
  }
  const ids = new Map();
  const actors = new Map();
  for (const name of names) {
    const event = selected.get(name);
    if (event?.event !== 'labeled' || ambiguous.has(name) || (expected && expected.get(name) !== event.id)) return null;
    const actor = event.actor;
    if (!actor || (name === label.name && (actor.id !== sender.id || !sameLogin(actor.login, sender.login)))) return null;
    if (!actors.has(actor.id)) {
      if (!await isMaintainer(github, context.repo, actor)) return null;
      actors.set(actor.id, actor.login);
    } else if (!sameLogin(actors.get(actor.id), actor.login)) return null;
    ids.set(name, event.id);
  }
  return ids;
}

module.exports = { isMaintainer, verifiedLabels };
