async function api(path, payload) {
  const response = await fetch("/api/" + path, payload ? {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  } : {});
  if (!response.ok) throw new Error("Request failed");
  return response.json();
}

function reportError() {
  alert("Could not reach your training data. Check your connection and cookies, then try again.");
}

async function loadAllData() {
  await api("summary")
    .then(data => {
      document.getElementById("readiness-score").textContent = data.readinessScore === null ? "-" : data.readinessScore + "%";
      element("level").textContent = data.readinessLevel + " / " + data.coverage + " of 9 categories practiced";
      element("coverage").value = data.coverage;
      document.getElementById("weak-skill").textContent = data.weakSkill;
      document.getElementById("tests-completed").textContent = data.testsCompleted;
    }).catch(reportError);

  api("recommendation").then(plan => {
    element("focus").textContent = plan.skillName || "Start your first assessment";
    element("advice").textContent = plan.action;
    element("practice").textContent = plan.title;
    element("practice").onclick = () => startTest(plan.scenarioId);
  }).catch(reportError);

  api("categories")
    .then(data => {
      renderCaseList("categories-list", data);

      const priority = [...data]
        .sort((a, b) => (a.lastScore ?? -1) - (b.lastScore ?? -1))
        .slice(0, 4);

      renderCaseList("dashboard-list", priority);
    }).catch(reportError);

  api("history")
    .then(data => {
      const body = document.getElementById("history-table-body");

      if (data.length === 0) {
        body.innerHTML = `<tr><td colspan="5">No tests completed yet.</td></tr>`;
        return;
      }

      body.innerHTML = data.map(entry => `
        <tr>
          <td>${entry.date}</td>
          <td>${entry.category}</td>
          <td>${entry.mode}</td>
          <td>${entry.difficulty}</td>
          <td>${entry.score}%</td>
        </tr>
      `).join("");
    }).catch(reportError);

  api("profile")
    .then(data => renderProfileBars(data)).catch(reportError);
}

loadAllData().catch(reportError);

function renderProfileBars(skills) {
  const container = document.getElementById("profile-bars");

  container.innerHTML = skills.map(skill => {
    const hasScore = skill.score !== null;
    const width = hasScore ? skill.score : 0;
    const label = hasScore ? `${skill.score}%` : "Not tested";

    return `
      <div class="profile-bar-row">
        <span class="profile-bar-label">${skill.name} <small>(${skill.weight}%)</small></span>
        <span class="profile-bar-track"><span class="profile-bar-fill" style="width: ${width}%"></span></span>
        <span class="profile-bar-value">${label}</span>
      </div>
    `;
  }).join("");
}

function renderCaseList(containerId, categories) {
  const container = document.getElementById(containerId);

  container.innerHTML = categories.map(cat => `
    <div class="case-row">
      <div class="case-row-text">
        <span class="case-row-title">${cat.name}</span>
        <span class="case-row-sub">${cat.sub}</span>
      </div>
      <span class="case-row-tag">${cat.difficulty}</span>
      <span class="case-row-score">${cat.lastScore !== null ? cat.lastScore + "%" : "Not tested"}</span>
      <button class="case-row-action" data-scenario-id="${cat.scenarioId || ""}">${cat.lastScore !== null ? "Retest" : "Start test"}</button>
    </div>
  `).join("");

  container.querySelectorAll(".case-row-action").forEach(button => {
    button.addEventListener("click", () => {
      const scenarioId = button.dataset.scenarioId;
      if (scenarioId) {
        startTest(scenarioId);
      } else {
        alert("No test built yet for this category.");
      }
    });
  });
}

let generation = 0;
const element = id => document.getElementById(id);

async function startTest(id) {
  const token = ++generation;
  try {
    const test = await api("scenario/" + id);
    if (token !== generation) return;
    test.answers = [];
    test.token = token;
    navLinks.forEach(link => link.classList.remove("is-active"));
    panels.forEach(panel => panel.hidden = panel.dataset.viewPanel !== "test");
    element("test-title").textContent = test.title;
    showStep(test, test.step);
  } catch {
    reportError();
  }
}

function showStep(test, step) {
  element("test-progress").textContent = test.total
    ? `Step ${test.answers.length + 1} of ${test.total}`
    : test.mode === "voice" ? "Adaptive call" : "Adaptive conversation";
  element("test-message").textContent = step.message;
  element("test-feedback").hidden = true;
  element("test-call-bar").hidden = test.mode !== "voice" || !window.speechSynthesis;
  element("test-listen-btn").onclick = () => {
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(step.message));
  };

  const choices = element("test-choices");
  choices.replaceChildren();
  for (const choice of step.choices) {
    const button = document.createElement("button");
    button.className = "test-choice-btn";
    button.textContent = choice.text;
    button.onclick = async () => {
      for (const item of choices.children) item.disabled = true;
      window.speechSynthesis?.cancel();
      const answers = [...test.answers, choice.id];
      try {
        const result = await api(`scenario/${test.id}/feedback`, { answers });
        if (generation !== test.token) return;
        test.answers = answers;
        choices.replaceChildren();
        element("test-call-bar").hidden = true;
        const feedback = element("test-feedback");
        feedback.hidden = false;
        feedback.className = "test-feedback " + (result.safe ? "is-safe" : "is-risky");
        const message = document.createElement("p");
        message.textContent = result.feedback;
        const next = document.createElement("button");
        next.className = "test-feedback-next";
        next.textContent = result.step ? "Next" : "See results";
        next.onclick = () => result.step ? showStep(test, result.step) : finishTest(test, next);
        feedback.replaceChildren(message, next);
        next.focus();
      } catch {
        if (generation !== test.token) return;
        for (const item of choices.children) item.disabled = false;
        reportError();
      }
    };
    choices.append(button);
  }
  choices.firstElementChild.focus();
}

async function finishTest(test, button) {
  button.disabled = true;
  try {
    const result = await api(`scenario/${test.id}/score`, {
      answers: test.answers, attempt: test.attempt
    });
    loadAllData().catch(reportError);
    const recommendation = await api("recommendation");
    if (generation !== test.token) return;
    element("test-title").textContent = "Test complete";
    element("test-progress").textContent = "";
    element("test-message").innerHTML = `
      <strong>${result.level} / ${result.score}% weighted score</strong>
      <p>${result.safeCount} of ${result.total} safe choices. Only tested skills count.</p>
      <p>${result.change === null ? "First attempt at this scenario." : "Change since your last attempt: " + (result.change > 0 ? "+" : "") + result.change + " percentage points."}</p>
      <p><strong>Focus area: ${recommendation.skillName}.</strong> ${recommendation.action}</p>
    `;
    for (const [label, id] of [["Practice: " + recommendation.title, recommendation.scenarioId], ["Retest", test.id]]) {
      const action = document.createElement("button");
      action.className = "case-row-action";
      action.textContent = label;
      action.onclick = () => startTest(id);
      element("test-message").append(action);
    }
    element("test-feedback").hidden = true;
  } catch {
    button.disabled = false;
    button.textContent = "Retry results";
    reportError();
  }
}

const navLinks = document.querySelectorAll(".rail-link");
const panels = document.querySelectorAll("[data-view-panel]");

navLinks.forEach(link => {
  link.addEventListener("click", () => {
    generation++;
    window.speechSynthesis?.cancel();

    navLinks.forEach(l => l.classList.remove("is-active"));
    link.classList.add("is-active");

    const target = link.dataset.view;

    panels.forEach(panel => {
      panel.hidden = panel.dataset.viewPanel !== target;
    });
  });
});

const examples = [
  ["Your application expires in two minutes. Confirm now.", "Urgency", "The deadline discourages checking. Open the application portal independently."],
  ["I am your director. Skip the usual approval process.", "Authority", "A job title is being used to bypass checks. Confirm with your manager through a known channel."],
  ["Someone posted a private photo of you. See who it was.", "Curiosity", "Missing details tempt you to click. Check notifications in the official app."],
  ["Pay a small fee to claim a guaranteed cash prize.", "Greed", "A promised reward makes an upfront fee seem worthwhile. Report the message."],
  ["Your family is in danger unless you send money.", "Fear", "The threat is meant to trigger panic. Contact your family directly using a trusted number."]
];

function showLesson(index) {
  const [prompt, answer, explanation] = examples[index];
  element("prompt").textContent = '"' + prompt + '" Which tactic is being used?';
  element("explanation").textContent = "";
  element("another").hidden = true;
  element("tactics").replaceChildren();
  for (const [, tactic] of examples) {
    const button = document.createElement("button");
    button.textContent = tactic;
    button.className = "case-row-action";
    button.onclick = () => {
      element("explanation").textContent = (tactic === answer ? "Correct. " : "Look for " + answer.toLowerCase() + ". ") + explanation;
      element("another").hidden = false;
      for (const item of element("tactics").children) item.disabled = true;
    };
    element("tactics").append(button);
  }
  element("another").onclick = () => showLesson((index + 1) % examples.length);
}
showLesson(0);
