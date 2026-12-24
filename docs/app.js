"use strict";

const language = document.getElementById("language");
language.addEventListener("click", () => {
  language.hash = location.hash;
});

const dialog = document.getElementsByTagName("dialog")[0];
const diagram = document.getElementById("diagram");
const viewport = document.getElementById("viewport");

if (dialog.showModal) {
  for (const link of document.getElementsByClassName("zoom")) {
    link.addEventListener("click", event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const preview = link.getElementsByTagName("img")[0];
      diagram.src = preview.currentSrc || preview.src;
      diagram.alt = preview.alt;
      diagram.classList.remove("large");
      dialog.showModal();
      viewport.scrollTo(0, 0);
    });
  }
  diagram.addEventListener("click", event => {
    const x = event.offsetX / diagram.width;
    const y = event.offsetY / diagram.height;
    diagram.classList.toggle("large");
    viewport.scrollTo(x * diagram.width - viewport.clientWidth / 2,
                      y * diagram.height - viewport.clientHeight / 2);
  });
  dialog.addEventListener("click", event => {
    if (event.target === dialog) dialog.close();
  });
}
