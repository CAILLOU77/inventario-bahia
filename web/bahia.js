const el = id => document.getElementById(id);
const dialogo = document.querySelector('dialog');
const productos = new Map();
const historial = [];

function registrar(op) {
  if (op.tipo !== 'alta' && (!Number.isInteger(op.cantidad) || op.cantidad < 1)) {
    throw Error('Las unidades deben ser un entero mayor que cero.');
  }
  if (op.tipo === 'alta') {
    if (productos.has(op.sku)) throw Error('El código ya está en uso.');
    productos.set(op.sku, {...op, unidades: 0});
    el('sku').add(new Option(op.nombre + ' · ' + op.sku, op.sku));
  } else {
    const p = productos.get(op.sku);
    const saldo = p.unidades + (op.tipo === 'entrada' ? op.cantidad : -op.cantidad);
    if (saldo < 0) throw Error('Stock insuficiente. Quedan ' + p.unidades + ' unidades.');
    p.unidades = saldo;
  }
  historial.push(op);
}

function nodo(tipo, texto) {
  const parte = document.createElement(tipo);
  parte.textContent = texto;
  return parte;
}

function previo() {
  const p = productos.get(el('sku').value);
  const cantidad = el('cantidad');
  const n = cantidad.valueAsNumber;
  const valido = cantidad.validity.valid && Number.isInteger(n) && n > 0;
  el('mov').querySelector('button').disabled = !valido;
  if (!p) return;
  const final = p.unidades + (el('tipo').value === 'entrada' ? n : -n);
  el('previo').textContent = !valido ? 'Elige una cantidad entera.'
    : final < 0 ? 'Solo hay ' + p.unidades + ' disponibles.'
    : p.unidades + ' disponibles → ' + final + ' al terminar' + (final <= p.minimo ? ' · Reponer' : '');
}

function dibujar() {
  const todos = [...productos.values()];
  const bajo = p => p.unidades <= p.minimo;
  el('totales').replaceChildren();
  for (const [valor, texto] of [[todos.length,'Productos'],
    [todos.reduce((t,p) => t+p.unidades,0),'Unidades'],[todos.filter(bajo).length,'Por reponer']]) {
    const caja = nodo('div','');
    caja.append(nodo('b',valor), texto);
    el('totales').append(caja);
  }
  const normal = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
  const lista = el('lista');
  lista.replaceChildren();
  for (const p of todos) {
    if (el('bajo').checked && !bajo(p)) continue;
    if (!normal(p.sku+' '+p.nombre).includes(normal(el('buscar').value.trim()))) continue;
    const fila = nodo('button','');
    fila.className = 'fila';
    fila.setAttribute('aria-pressed', p.sku === el('sku').value);
    const izq = nodo('span',p.nombre);
    izq.append(nodo('em',p.sku + ' · mín. ' + p.minimo));
    const der = nodo('span','');
    der.append(nodo('strong',p.unidades), nodo('em', bajo(p) ? 'Reponer' : 'En stock'));
    if (bajo(p)) der.className = 'alerta';
    fila.append(izq,der);
    fila.onclick = () => {
      el('sku').value = p.sku;
      el('aviso').textContent = '';
      dibujar();
      el('tipo').focus();
    };
    lista.append(fila);
  }
  if (!lista.childElementCount) lista.textContent = 'Sin coincidencias.';
  const flujo = {entrada:0,salida:0};
  el('historial').replaceChildren();
  for (const op of historial) {
    if (op.tipo === 'alta') continue;
    flujo[op.tipo] += op.cantidad;
    el('historial').prepend(nodo('li',op.sku+' · '+op.tipo+' · '+op.cantidad));
  }
  el('barras').replaceChildren();
  for (const [tipo,n] of Object.entries(flujo)) {
    const linea = nodo('div','');
    const barra = nodo('b','');
    barra.style.width = (n / Math.max(1, flujo.entrada, flujo.salida) * 55) + '%';
    linea.append(nodo('span', tipo === 'entrada' ? 'Entradas' : 'Salidas'), barra, String(n));
    el('barras').append(linea);
  }
  previo();
}

el('mov').onsubmit = e => {
  e.preventDefault();
  const sku = el('sku').value;
  try {
    registrar({sku, tipo:el('tipo').value, cantidad:el('cantidad').valueAsNumber});
    dibujar();
    el('aviso').textContent = sku + ' · Movimiento registrado. Saldo: ' + productos.get(sku).unidades;
  } catch (err) { el('aviso').textContent = err.message; }
};
el('mov').oninput = () => { el('aviso').textContent = ''; previo(); };
el('sku').onchange = el('buscar').oninput = el('bajo').onchange = dibujar;
el('nuevo').onclick = () => { el('error').textContent = ''; dialogo.showModal(); };
el('cerrar').onclick = () => dialogo.close();
el('crear').onsubmit = e => {
  e.preventDefault();
  const sku = el('codigo').value.toUpperCase();
  const nombre = el('nombre').value.trim();
  if (!nombre || /[\p{C}\p{Zl}\p{Zp}]|[^\S ]/u.test(nombre)) {
    el('error').textContent = 'Revisa el nombre del producto.';
    return;
  }
  try {
    registrar({tipo:'alta',sku,nombre,minimo:el('minimo').valueAsNumber});
    el('sku').value = sku;
    el('tipo').value = 'entrada';
    el('buscar').value = el('aviso').textContent = '';
    el('bajo').checked = false;
    dialogo.close();
    e.target.reset();
    dibujar();
    el('cantidad').focus();
  } catch (err) { el('error').textContent = err.message; }
};
el('exportar').onclick = () => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(historial,null,2)],{type:'application/json'}));
  a.download = 'movimientos.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
};
fetch('ejemplo.json').then(r => r.json()).then(ops => {
  ops.forEach(registrar);
  dibujar();
}).catch(() => { el('aviso').textContent = 'No se pudo cargar el ejemplo. Recarga la página.'; });
