import {AgreementReadError, listLibraries, listStarters, onyx, readAgreementJob} from "./sdk/index.js";

const byId = id => document.getElementById(id);
const node = (tag, text, classes) => {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (classes) element.className = classes;
  return element;
};

const quickstart = byId("quickstart-code");
const defaultQuickstart = quickstart.textContent;
const starterChoice = byId("starter-choice");
const defaultStarter = starterChoice.value;
const feedback = byId("feedback");
let noticeTimer;
function notice(text) {
  feedback.textContent = text;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => { feedback.textContent = ""; }, 5000);
}

const starters = listStarters();
function selectStarter(key) {
  starterChoice.value = key;
  quickstart.textContent = defaultQuickstart.replace(`--pattern ${defaultStarter}`, `--pattern ${key}`);
}
starterChoice.replaceChildren(...starters.map(starter => new Option(starter.key, starter.key)));
starterChoice.disabled = false;
selectStarter(defaultStarter);
starterChoice.addEventListener("change", () => selectStarter(starterChoice.value));

byId("starter-list").replaceChildren(...starters.map(starter => {
  const tile = node("article", undefined, "panel tile");
  const link = node("a", `Use ${starter.key} in the quickstart ↘`);
  link.href = "#quickstart";
  link.addEventListener("click", () => selectStarter(starter.key));
  tile.append(node("p", starter.key, "tag"), node("h3", starter.title), node("p", starter.purpose), link);
  return tile;
}));

const libraryUse = {
  approvals: "Require decisions from named approvers before a step can proceed.",
  disputes: "Track a contest and its resolution by the designated decision-maker.",
  evidence: "Attach evidence references to a decision.",
  grants: "Delegate a scoped capability and check its expiry.",
  schedule: "Check whether a transition is due.",
};
byId("library-list").replaceChildren(...listLibraries().map(library => {
  const tile = node("article", undefined, "panel tile");
  tile.append(node("h3", library.key), node("p", libraryUse[library.key]),
    node("code", library.modulePath, "tag"));
  return tile;
}));

if (navigator.clipboard?.writeText) {
  for (const button of document.querySelectorAll("[data-copy]")) {
    button.hidden = false;
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(byId(button.dataset.copy).textContent);
        notice("Copied to clipboard.");
      } catch {
        notice("Clipboard unavailable. Select and copy the command manually.");
      }
    });
  }
}

const form = byId("job-form");
const field = byId("job-id");
const status = byId("job-status");
const result = byId("job-result");
const retry = byId("retry");
const chainView = byId("chain-view");
const chainBase = `${onyx.web}/${onyx.agreement.replace(/^gno\.land\//, "")}`;
let revision = 0;
let request;
let lastJob = 1;

async function read(rawId) {
  const current = ++revision;
  request?.abort();
  retry.hidden = result.hidden = true;
  result.replaceChildren();
  chainView.href = chainBase;
  const id = Number(rawId);
  if (!/^[1-9]\d*$/.test(String(rawId)) || !Number.isSafeInteger(id)) {
    field.setAttribute("aria-invalid", "true");
    status.textContent = "Enter a positive whole-number job ID.";
    field.focus();
    return;
  }
  field.removeAttribute("aria-invalid");
  lastJob = id;
  chainView.href = `${chainBase}:${id}`;
  request = new AbortController();
  const signal = AbortSignal.any([request.signal, AbortSignal.timeout(10000)]);
  status.textContent = `Reading job ${id} from Onyx…`;
  try {
    const job = await readAgreementJob(id, {signal});
    if (current !== revision) return;
    if (!job) {
      status.textContent = `Job ${id} was not found on ${onyx.chainId}.`;
      return;
    }
    const rows = [
      ["Network (configured)", job.source.chainId], ["Job ID", job.id],
      ["State", job.state], ["Standing decision", job.stands ?? "None"],
      ["Grant (live)", job.delegation ?? "None"], ["Report / approvals", job.report ?? "None"],
      ["Contest", job.contest ?? "None"], ["Realm", job.source.realm],
    ];
    const children = rows.map(([name, value]) => {
      const row = node("div", undefined, name === "Realm" ? "wide" : undefined);
      row.append(node("dt", name), node("dd", value));
      return row;
    });
    const row = node("div", undefined, "wide");
    const value = node("dd");
    const source = node("a", "Raw RPC response ↗");
    source.href = job.source.rpcUrl;
    value.append(source);
    row.append(node("dt", "Evidence source"), value);
    result.replaceChildren(...children, row);
    result.hidden = false;
    status.textContent = `Job ${id} loaded from Onyx.`;
  } catch (error) {
    if (current !== revision) return;
    status.textContent = error instanceof AgreementReadError && error.code === "malformed"
      ? "Onyx returned an unrecognized response. No job state was accepted."
      : "Could not reach the Onyx job data. No job state is available.";
    retry.hidden = false;
  }
}

form.hidden = false;
status.textContent = "Read job 1, or enter a different ID.";
form.addEventListener("submit", event => {
  event.preventDefault();
  read(field.value.trim());
});
retry.addEventListener("click", () => {
  field.value = String(lastJob);
  read(lastJob);
});

function openExample() {
  if (location.hash === "#examples" && revision === 0) read(1);
}
window.addEventListener("hashchange", openExample);
openExample();
