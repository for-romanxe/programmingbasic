const canvas = document.querySelector("#impress");
const steps = Array.from(canvas.querySelectorAll(".step"));
const position = document.querySelector("#position");
const overview = document.querySelector("#overview");
const demoFrame = document.querySelector("#demo iframe");
const previous = document.querySelector("#previous");
const next = document.querySelector("#next");
const presentation = impress();

if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
  canvas.dataset.transitionDuration = "0";
}

canvas.addEventListener("impress:stepenter", ({ target }) => {
  for (const step of steps) {
    step.inert = step !== target;
  }

  position.value = target === overview
    ? "전체"
    : `${steps.indexOf(target) + 1} / ${steps.length - 1}`;

  if (target.id === "demo" && demoFrame.hidden) {
    demoFrame.src = demoFrame.dataset.src;
    demoFrame.hidden = false;
  }
});

previous.addEventListener("click", () => presentation.prev());
next.addEventListener("click", () => presentation.next());
document.querySelector("#speaker").addEventListener("click", () => {
  canvas.dispatchEvent(new CustomEvent("impress:console:open"));
});
document.querySelector("#restart-demo").addEventListener("click", () => {
  demoFrame.src = demoFrame.dataset.src;
});

// The bundled navigation plugin uses Tab for slide changes. Keep native focus
// navigation so presenters can reach the app and the overview links.
for (const type of ["keydown", "keyup"]) {
  window.addEventListener(type, (event) => {
    const isControl = event.target instanceof Element && event.target.closest("button, a");
    if (event.key === "Tab" || (event.key === " " && isControl)) {
      event.stopPropagation();
    }
  }, true);
}

presentation.init();
