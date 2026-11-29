const avisoProximamente = document.getElementById("aviso-proximamente");
document.querySelectorAll("[data-proximamente]").forEach((boton) => {
  boton.addEventListener("click", () => avisoProximamente.showModal());
});

// HispaPort: filtro por país del ranking. La web funciona igual sin JavaScript.
(() => {
  const chips = document.querySelectorAll(".chip[data-filtro]");
  const filas = document.querySelectorAll(".ranking .fila");
  const vacio = document.querySelector(".vacio-filtro");
  if (!chips.length) return;

  const aplicar = (codigo) => {
    let visibles = 0;
    filas.forEach((f) => {
      const ver = !codigo || f.dataset.pais === codigo;
      f.hidden = !ver;
      if (ver) visibles++;
    });
    chips.forEach((c) => c.setAttribute("aria-pressed", String(c.dataset.filtro === codigo)));
    if (vacio) vacio.hidden = visibles > 0;
  };

  chips.forEach((c) => c.addEventListener("click", () => {
    aplicar(c.dataset.filtro);
    const url = new URL(location.href);
    if (c.dataset.filtro) url.searchParams.set("pais", c.dataset.filtro);
    else url.searchParams.delete("pais");
    history.replaceState(null, "", url);
  }));

  const inicial = new URLSearchParams(location.search).get("pais");
  if (inicial && [...chips].some((c) => c.dataset.filtro === inicial)) aplicar(inicial);
})();
