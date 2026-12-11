// Cliente de la web app (Vue 3 + Vuetify 3, Material Design).
// Usa la misma API del backend: /api/chat, /api/nueva, /api/estado.
const { createApp, nextTick } = Vue;
const { createVuetify } = Vuetify;

const TOOLS = {
  consultar_normativa: { nombre: "Normativa", icono: "mdi-book-open-variant", color: "deep-purple" },
  buscar_lugar: { nombre: "Lugares", icono: "mdi-map-marker", color: "teal" },
  recomendar_lugares: { nombre: "Recomendación", icono: "mdi-star-outline", color: "teal" },
  planificar_itinerario: { nombre: "Rutas", icono: "mdi-routes", color: "blue" },
  identificar_placa: { nombre: "Multimodal", icono: "mdi-camera-outline", color: "orange" },
  reservar_itinerario: { nombre: "Acción", icono: "mdi-pencil-outline", color: "green" },
  validar_input: { nombre: "Filtro de entrada", icono: "mdi-shield-alert-outline", color: "red" },
};

const ESCENARIO = "Hola, estoy en la Plaza Grande. Es {dia} y son las 10:00. Tengo 4 horas, me encanta la historia " +
  "colonial y el arte religioso, quiero probar comida típica y no me interesan los teatros.";

const SUGERENCIAS = [
  { texto: "Escenario miércoles", icono: "mdi-calendar-star", msg: ESCENARIO.replace("{dia}", "miércoles") },
  { texto: "Placa de prueba", icono: "mdi-camera", msg: "¿Y esto? ¿Lo puedo agregar?", placa: true },
  { texto: "Flash", icono: "mdi-flash", msg: "¿Puedo usar flash dentro de la iglesia?" },
  { texto: "Hotel", icono: "mdi-bed", msg: "¿Cuál es el mejor hotel del centro?" },
  { texto: "Mismo pedido un lunes", icono: "mdi-calendar-remove", msg: ESCENARIO.replace("{dia}", "lunes") },
  { texto: "Silla de ruedas", icono: "mdi-wheelchair-accessibility",
    msg: "Hola, voy en silla de ruedas. Estoy en la Plaza Grande, es miércoles a las 10:00 y tengo 4 horas. Me gusta la historia colonial y el arte religioso." },
  { texto: "Agregar la Basílica", icono: "mdi-church", msg: "Quiero agregar también la Basílica del Voto Nacional." },
  { texto: "Reservar sin personas", icono: "mdi-ticket-outline", msg: "Quiero reservar el itinerario, me llamo Ana Torres." },
  { texto: "Lugar ambiguo", icono: "mdi-help-circle-outline", msg: "¿Dónde queda Santo Domingo?" },
];

const BIENVENIDA = "¡Hola, bienvenido a Quito! Soy tu guía del Centro Histórico. Cuéntame dónde estás, qué día es, " +
  "a qué hora empiezas, cuánto tiempo tienes y qué te gusta, y te armo un recorrido a pie. " +
  "También puedes subir la foto de una placa para saber qué lugar es.";

function escapar(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// Markdown mínimo: negrita, cursiva, listas y párrafos (el texto se escapa antes de convertirlo)
function markdown(md) {
  const lineas = escapar(md).split("\n");
  let html = "", lista = null;
  const cerrar = () => { if (lista) { html += `</${lista}>`; lista = null; } };
  for (let l of lineas) {
    l = l.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/(^|\s)\*(\S.+?)\*/g, "$1<i>$2</i>");
    let m;
    if ((m = l.match(/^\s*\d+\.\s+(.*)/))) { if (lista !== "ol") { cerrar(); html += "<ol>"; lista = "ol"; } html += `<li>${m[1]}</li>`; }
    else if ((m = l.match(/^\s*[-*•]\s+(.*)/))) { if (lista !== "ul") { cerrar(); html += "<ul>"; lista = "ul"; } html += `<li>${m[1]}</li>`; }
    else { cerrar(); if (l.trim()) html += `<p>${l}</p>`; }
  }
  cerrar();
  return html;
}

const usd = (n) => "USD " + Number(n || 0).toFixed(2).replace(".", ",");

const app = createApp({
  template: "#tpl-app",
  data() {
    return {
      modelo: window.MODELO_LLM || "",
      mensajes: [{ rol: "bot", html: markdown(BIENVENIDA) }],
      sugerencias: SUGERENCIAS,
      texto: "",
      archivo: null,
      enviando: false,
      it: null,
      reserva: null,
      oscuro: localStorage.getItem("tema") === "oscuro",
      error: { ver: false, texto: "" },
    };
  },
  computed: {
    urlMapa() { return this.it && this.it.mapa ? `/mapas/${this.it.mapa}` : null; },
    kpis() {
      const it = this.it;
      return [
        { titulo: "horario", valor: `${it.hora_inicio}–${it.hora_fin}`, icono: "mdi-clock-outline", color: "primary" },
        { titulo: "minutos usados", valor: `${it.minutos_usados}/${it.minutos_disponibles}`, icono: "mdi-timer-sand", color: "secondary" },
        { titulo: "entradas / persona", icono: "mdi-cash", color: "success",
          valor: usd(it.costo_entradas_usd) + (it.costo_taxi_usd ? ` + taxi ${usd(it.costo_taxi_usd)}` : "") },
        { titulo: "interés total", valor: Number(it.interes_total).toFixed(2), icono: "mdi-heart-outline", color: "error" },
      ];
    },
    filasComparacion() {
      const c = this.it.comparacion;
      const fila = (k, f) => ({ k, e: f(c.exacta), v: f(c.voraz) });
      return [
        fila("Interés total", (s) => Number(s.interes).toFixed(3)),
        fila("Minutos usados", (s) => s.minutos),
        fila("Estados evaluados", (s) => s.nodos.toLocaleString("es")),
        fila("Tiempo de cálculo", (s) => `${s.ms} ms`),
        fila("Paradas", (s) => s.paradas.join(" → ")),
      ];
    },
  },
  methods: {
    usd,
    infoTool(nombre) { return TOOLS[nombre] || { nombre, icono: "mdi-tools", color: "grey" }; },
    alternarTema() {
      this.oscuro = !this.oscuro;
      this.$vuetify.theme.global.name = this.oscuro ? "quitoOscuro" : "quito";
      localStorage.setItem("tema", this.oscuro ? "oscuro" : "claro");
    },
    async bajar() {
      await nextTick();
      const el = this.$refs.lista;
      if (el) el.scrollTop = el.scrollHeight;
    },
    elegirArchivo(e) { this.archivo = e.target.files[0] || null; },
    quitarArchivo() { this.archivo = null; this.$refs.inputImg.value = ""; },
    async usarSugerencia(s) {
      if (s.placa) {
        const blob = await (await fetch("/imagenes/placa_compania_de_jesus.png")).blob();
        this.archivo = new File([blob], "placa_compania_de_jesus.png", { type: "image/png" });
      }
      this.enviar(s.msg);
    },
    async enviar(msg) {
      if (this.enviando || (!msg.trim() && !this.archivo)) return;
      const fd = new FormData();
      fd.append("mensaje", msg);
      let imagen = null;
      if (this.archivo) { fd.append("imagen", this.archivo); imagen = URL.createObjectURL(this.archivo); }
      this.mensajes.push({ rol: "user", html: escapar(msg || "(imagen)").replace(/\n/g, "<br>"), imagen });
      this.texto = "";
      this.quitarArchivo();
      this.enviando = true;
      this.mensajes.push({ rol: "bot", escribiendo: true });
      const espera = this.mensajes[this.mensajes.length - 1];
      this.bajar();
      try {
        const r = await fetch("/api/chat", { method: "POST", body: fd });
        const data = await r.json();
        Object.assign(espera, {
          escribiendo: false, html: markdown(data.respuesta || "(sin respuesta)"),
          trazas: data.trazas || [], tokens: data.tokens, verTrazas: false,
        });
        this.it = data.itinerario || null;
        this.reserva = data.reserva || null;
      } catch (e) {
        Object.assign(espera, { escribiendo: false, html: "No pude conectarme con el servidor. ¿Está corriendo uvicorn?" });
        this.error = { ver: true, texto: "Error de conexión con el servidor" };
      } finally {
        this.enviando = false;
        this.bajar();
      }
    },
    async nuevaConversacion() {
      await fetch("/api/nueva", { method: "POST" });
      this.mensajes = [{ rol: "bot", html: markdown(BIENVENIDA) }];
      this.it = null;
      this.reserva = null;
      this.quitarArchivo();
    },
  },
  async mounted() {
    try {
      const d = await (await fetch("/api/estado")).json();
      this.it = d.itinerario || null;
      this.reserva = d.reserva || null;
    } catch (e) { /* sin estado previo */ }
  },
});

// Paleta inspirada en el Centro Histórico: azul colonial y dorado de los retablos
const colores = {
  primary: "#1E3A5F", secondary: "#B8860B", success: "#2E7D32", warning: "#E65100",
  info: "#0277BD", error: "#C62828",
};
const vuetify = createVuetify({
  theme: {
    defaultTheme: localStorage.getItem("tema") === "oscuro" ? "quitoOscuro" : "quito",
    themes: {
      quito: { dark: false, colors: { ...colores, background: "#F4F1EA", surface: "#FFFFFF", "surface-variant-suave": "#EEF1F5" } },
      quitoOscuro: { dark: true, colors: { ...colores, primary: "#90B4E0", secondary: "#E0B04A",
        background: "#121418", surface: "#1C1F26", "surface-variant-suave": "#2A2F3A" } },
    },
  },
  defaults: { VBtn: { style: "text-transform: none; letter-spacing: normal;" } },
});

app.use(vuetify).mount("#app");
