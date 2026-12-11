(() => {
  if (location.origin !== "https://codenames.typeowl.ru" || window !== window.top) return;

  function readBoard(form) {
    const team = form.closest(".team");
    const ours = ["red", "blu", "grn"].find(color => team.classList.contains(color));
    const board = { ours: [], opponents: [], neutral: [], assassin: [], all: [] };
    for (const card of document.querySelectorAll(".words .word")) {
      const word = card.querySelector(".word-label").textContent.trim();
      board.all.push(word);
      if (card.classList.contains("word-guessed")) continue;
      const color = ["red", "blu", "grn", "white", "black"].find(c => card.classList.contains("word-" + c));
      if (!color) throw new Error("Дождитесь появления цветов на доске.");
      const group = color === ours ? "ours" : ({ white: "neutral", black: "assassin" }[color] || "opponents");
      board[group].push(word);
    }
    if (!board.ours.length) throw new Error("На доске нет закрытых карточек вашей команды.");
    return board;
  }

  function mount(form) {
    const input = form.querySelector("#command-input");
    if (!input) return null;
    input.readOnly = true;
    const submit = form.querySelector(".add-command-button, button[type=submit]");
    if (submit) submit.disabled = true;

    let currentClue;

    function sameBoard(room, snapshot) {
      return location.hash === room && JSON.stringify(readBoard(form)) === snapshot;
    }

    const panel = document.createElement("div");
    Object.assign(panel.style, { marginTop: "6px", zIndex: "1" });
    const button = document.createElement("button");
    button.type = "button";
    button.className = "primary";
    button.textContent = "Предложить шифр";
    Object.assign(button.style, { width: "100%", padding: "7px 4px", fontSize: "12px", textAlign: "center" });
    const status = document.createElement("div");
    status.setAttribute("role", "status");
    Object.assign(status.style, { fontSize: "12px", color: "var(--sub)", overflowWrap: "anywhere" });
    panel.append(button, status);
    form.after(panel);

    // Отправить можно только сгенерированный ответ для текущей доски.
    form.addEventListener("submit", event => {
      try {
        if (currentClue && input.value === currentClue.text
            && sameBoard(currentClue.room, currentClue.snapshot)) return;
      } catch {
        // Пока доска обновляется, отправка невозможна.
      }

      event.preventDefault();
      event.stopImmediatePropagation();
      if (submit) submit.disabled = true;
      status.textContent = "Получите подсказку для текущей доски.";
    }, true);

    button.addEventListener("click", async () => {
      currentClue = undefined;
      if (submit) submit.disabled = true;
      const room = location.hash;
      button.disabled = true;
      button.setAttribute("aria-busy", "true");
      button.textContent = "Думаю…";
      status.textContent = "";
      try {
        const board = readBoard(form);
        const snapshot = JSON.stringify(board);
        const result = await window.suggestCaptainClue(board);
        if (!form.isConnected || location.hash !== room) return;
        if (!sameBoard(room, snapshot)) {
          throw new Error("Доска изменилась. Получите новую подсказку.");
        }
        if (result.error) throw new Error(result.error);
        currentClue = { text: result.clue, room, snapshot };
        input.value = result.clue;
        input.dispatchEvent(new Event("input", { bubbles: true }));
        if (submit) submit.disabled = false;
        (submit || input).focus();
      } catch (error) {
        status.textContent = error.message;
      } finally {
        button.disabled = false;
        button.removeAttribute("aria-busy");
        button.textContent = "Предложить шифр";
      }
    });
    return panel;
  }

  let previousForm;
  let panel;
  function sync() {
    const form = document.querySelector("form.add-command");
    if (form === previousForm && (!form || panel?.isConnected)) return;
    panel?.remove();
    previousForm = form;
    panel = form ? mount(form) : null;
  }
  new MutationObserver(sync).observe(document, { childList: true, subtree: true });
  sync();
})();
