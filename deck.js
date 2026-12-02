const demoSlide = document.querySelector("#demo");
const demoFrame = demoSlide.querySelector("iframe");
const restartDemo = document.querySelector("#restart-demo");
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function openDemo() {
  demoFrame.src = "./app/#/menu";
  demoFrame.hidden = false;
}

function loadDemoSlide({ currentSlide }) {
  if (currentSlide === demoSlide && demoFrame.hidden && window === window.top) {
    openDemo();
  }
}

Reveal.on("ready", loadDemoSlide);
Reveal.on("slidechanged", loadDemoSlide);
restartDemo.addEventListener("click", openDemo);

Reveal.initialize({
  width: 1280,
  height: 720,
  margin: 0.06,
  hash: true,
  slideNumber: "c/t",
  transition: reducedMotion ? "none" : "slide",
  plugins: [RevealHighlight, RevealNotes],
});
