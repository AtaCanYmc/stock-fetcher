document.querySelectorAll("[data-tabs]").forEach((group) => {
  const list = group.querySelector("[data-tablist]");
  const tabs = Array.from(list.querySelectorAll("[data-tab]"));
  const panels = tabs.map((tab) => document.getElementById(tab.dataset.tab));

  if (!tabs.length || panels.some((panel) => !panel || !group.contains(panel))) return;

  list.setAttribute("role", "tablist");
  tabs.forEach((tab, index) => {
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", panels[index].id);
    panels[index].setAttribute("role", "tabpanel");
    panels[index].setAttribute("aria-labelledby", tab.id);
    panels[index].tabIndex = 0;
  });

  function activate(selected, focus = false) {
    tabs.forEach((tab, index) => {
      const active = index === selected;
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
      panels[index].hidden = !active;
    });
    if (focus) tabs[selected].focus();
  }

  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => activate(index));
    tab.addEventListener("keydown", (event) => {
      const next = {
        ArrowLeft: (index - 1 + tabs.length) % tabs.length,
        ArrowRight: (index + 1) % tabs.length,
        Home: 0,
        End: tabs.length - 1,
      }[event.key];
      if (next === undefined) return;
      event.preventDefault();
      activate(next, true);
    });
  });

  activate(0);
  list.hidden = false;
});

document.querySelectorAll(".doc-content pre > code").forEach((code, index) => {
  code.id = `snippet-${index}`;
  const block = document.createElement("div");
  block.className = "code";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "copy";
  button.textContent = "Copy";
  button.setAttribute("aria-label", "Copy code");
  button.dataset.copyTarget = code.id;
  code.parentElement.replaceWith(block);
  block.append(code.parentElement, button);
});

const copyStatus = document.getElementById("copy-status");
document.querySelectorAll("[data-copy-target]").forEach((button) => {
  const snippet = document.getElementById(button.dataset.copyTarget);
  if (!snippet) return;

  let reset;
  button.hidden = false;
  button.addEventListener("click", async () => {
    clearTimeout(reset);
    try {
      await navigator.clipboard.writeText(snippet.textContent.trim());
      button.textContent = "Copied";
      if (copyStatus) copyStatus.textContent = "Copied to clipboard.";
    } catch {
      const selection = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(snippet);
      selection.removeAllRanges();
      selection.addRange(range);
      button.textContent = "Selected";
      if (copyStatus) copyStatus.textContent = "Clipboard unavailable. The text is selected for manual copy.";
    }
    reset = setTimeout(() => {
      button.textContent = "Copy";
      if (copyStatus) copyStatus.textContent = "";
    }, 2200);
  });
});

document.querySelectorAll(".mobile-nav").forEach((menu) => {
  menu.addEventListener("click", (event) => {
    if (event.target.closest("a")) menu.open = false;
  });
  menu.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && menu.open) {
      menu.open = false;
      menu.querySelector("summary").focus();
    }
  });
});
