/* =============================================
   POS Terminal JavaScript
   Multi-unit selection + cart + AJAX sale
   ============================================= */

let cart = {};
let paymentMethod = 'cash';
let POS_PRODUCTS = {};

try {
  const dataEl = document.getElementById('pos-products-data');
  if (dataEl) POS_PRODUCTS = JSON.parse(dataEl.textContent || '{}');
} catch {
  POS_PRODUCTS = {};
}

let modalState = {
  product: null,
  selectedUnit: null,
};

/* ─── Mobile cart toggle ──────────────────── */
function toggleMobileCart() {
  const right = document.getElementById('pos-right');
  right.classList.toggle('open');
}

function updateCartBadge(count) {
  const badge = document.getElementById('cart-badge');
  if (badge) badge.textContent = formatQty(count);
}

/* ─── Product & unit selection ────────────── */
function getUnitsForProduct(product) {
  if (product.units && Array.isArray(product.units) && product.units.length > 0) {
    return product.units;
  }
  return [{
    id: null,
    name: product.unit ? `1 ${product.unit}` : '1 unit',
    conversion_factor: '1',
    selling_price: String(product.price),
    is_overridden: false,
    is_default: true,
  }];
}

function selectProduct(id) {
  const product = POS_PRODUCTS[String(id)];
  if (!product) return;

  const units = getUnitsForProduct(product);
  if (units.length > 1) {
    openUnitModal(product, units);
  } else {
    addToCart(product.id, units[0], 1);
  }
}

function openUnitModal(product, units) {
  modalState.product = product;
  modalState.selectedUnit = units.find(u => u.is_default) || units[0];

  document.getElementById('unit-modal-title').textContent = product.name;
  document.getElementById('unit-modal-stock').textContent =
    `Available stock: ${product.display_quantity || product.quantity} ${product.unit || ''}`;

  const qtyInput = document.getElementById('unit-modal-qty');
  qtyInput.value = '1';
  qtyInput.step = product.allow_decimal ? 'any' : '1';
  qtyInput.min = product.allow_decimal ? '0.001' : '1';

  const optWrap = document.getElementById('unit-modal-options');
  optWrap.innerHTML = '';

  units.forEach(unit => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'unit-opt-btn' + (unit === modalState.selectedUnit ? ' selected' : '');
    btn.innerHTML = `
      <span class="unit-opt-name">${escapeHtml(unit.name)}</span>
      <span class="unit-opt-price">${fmt(parseFloat(unit.selling_price))}</span>
      <span class="unit-opt-factor">Factor: ${escapeHtml(unit.conversion_factor)} ${escapeHtml(product.unit || '')}</span>
    `;
    btn.addEventListener('click', () => {
      modalState.selectedUnit = unit;
      optWrap.querySelectorAll('.unit-opt-btn').forEach(b => b.classList.remove('selected'));
      btn.classList.add('selected');
      updateModalSummary();
    });
    optWrap.appendChild(btn);
  });

  updateModalSummary();
  document.getElementById('unit-modal').style.display = 'flex';
}

function closeUnitModal() {
  document.getElementById('unit-modal').style.display = 'none';
  modalState.product = null;
  modalState.selectedUnit = null;
}

function stepModalQty(delta) {
  const input = document.getElementById('unit-modal-qty');
  const current = parseFloat(input.value) || 0;
  const next = Math.max(1, current + delta);
  input.value = next;
  updateModalSummary();
}

function updateModalSummary() {
  if (!modalState.product || !modalState.selectedUnit) return;
  const qty = Math.max(0, parseFloat(document.getElementById('unit-modal-qty').value) || 0);
  const price = parseFloat(modalState.selectedUnit.selling_price) || 0;
  const factor = parseFloat(modalState.selectedUnit.conversion_factor) || 1;
  const lineTotal = price * qty;
  const deduct = Math.round((qty * factor + Number.EPSILON) * 1000) / 1000;

  document.getElementById('unit-modal-total').textContent = fmt(lineTotal);
  document.getElementById('unit-modal-deduct').textContent =
    `${deduct} ${modalState.product.unit || ''}`;
}

function confirmUnitSelection() {
  if (!modalState.product || !modalState.selectedUnit) return;
  const qty = parseFloat(document.getElementById('unit-modal-qty').value);
  if (!Number.isFinite(qty) || qty <= 0) {
    flashMsg('Enter a valid quantity.');
    return;
  }
  if (!modalState.product.allow_decimal && !Number.isInteger(qty)) {
    flashMsg(`Fractional quantity is not allowed for ${modalState.product.name}`);
    return;
  }
  const ok = addToCart(modalState.product.id, modalState.selectedUnit, qty);
  if (ok) closeUnitModal();
}

/* ─── Cart operations ─────────────────────── */
function makeLineKey(productId, unitId) {
  return `${productId}:${unitId !== null && unitId !== undefined ? unitId : 'base'}`;
}

function getProductUsedBaseQty(productId, excludeKey = null) {
  return Object.entries(cart).reduce((sum, [key, item]) => {
    if (key === excludeKey || item.productId !== productId) return sum;
    return sum + item.qty * item.conversionFactor;
  }, 0);
}

function addToCart(productId, unitObjOrName, addQty = 1, legacyQuantity = null) {
  let product = POS_PRODUCTS[String(productId)];
  let unit = null;

  // Backward-compatible signature support if called as addToCart(id, name, price, stock)
  if (typeof unitObjOrName === 'string') {
    const legacyPrice = addQty;
    addQty = 1;
    if (!product) {
      product = {
        id: productId,
        name: unitObjOrName,
        unit: 'unit',
        price: String(legacyPrice),
        quantity: legacyQuantity || 0,
        allow_decimal: false,
        units: [],
      };
      POS_PRODUCTS[String(productId)] = product;
    }
    unit = getUnitsForProduct(product)[0];
  } else {
    unit = unitObjOrName || getUnitsForProduct(product)[0];
  }

  if (!product || !unit) return false;

  const factor = parseFloat(unit.conversion_factor) || 1;
  const price = parseFloat(unit.selling_price) || 0;
  const key = makeLineKey(product.id, unit.id);
  const existingQty = cart[key] ? cart[key].qty : 0;
  const newQty = Math.round((existingQty + addQty + Number.EPSILON) * 1000) / 1000;

  const usedOther = getProductUsedBaseQty(product.id, key);
  const neededBase = usedOther + newQty * factor;
  if (neededBase > product.quantity + 1e-6) {
    flashMsg(`Only ${product.display_quantity || product.quantity} ${product.unit || ''} in stock`);
    return false;
  }

  cart[key] = {
    key,
    productId: product.id,
    name: product.name,
    baseUnit: product.unit || '',
    allowDecimal: Boolean(product.allow_decimal),
    stockQty: product.quantity,
    sellingUnitId: unit.id,
    unitName: unit.name,
    conversionFactor: factor,
    price,
    qty: newQty,
  };

  renderCart();
  flashTile(product.id);
  return true;
}

function updateQty(lineKey, delta) {
  const item = cart[lineKey];
  if (!item) return;
  const newQty = Math.round((item.qty + delta + Number.EPSILON) * 1000) / 1000;
  if (newQty <= 0) {
    delete cart[lineKey];
  } else {
    const usedOther = getProductUsedBaseQty(item.productId, lineKey);
    const neededBase = usedOther + newQty * item.conversionFactor;
    if (neededBase > item.stockQty + 1e-6) {
      flashMsg(`Only ${item.stockQty} ${item.baseUnit} in stock`);
      return;
    }
    item.qty = newQty;
  }
  renderCart();
}

function setLineQty(lineKey, rawVal) {
  const item = cart[lineKey];
  if (!item) return;
  const newQty = parseFloat(rawVal);
  if (!Number.isFinite(newQty) || newQty <= 0) {
    delete cart[lineKey];
    renderCart();
    return;
  }
  if (!item.allowDecimal && !Number.isInteger(newQty)) {
    flashMsg(`Whole numbers only for ${item.name}`);
    renderCart();
    return;
  }
  const usedOther = getProductUsedBaseQty(item.productId, lineKey);
  const neededBase = usedOther + newQty * item.conversionFactor;
  if (neededBase > item.stockQty + 1e-6) {
    flashMsg(`Only ${item.stockQty} ${item.baseUnit} in stock`);
    renderCart();
    return;
  }
  item.qty = Math.round((newQty + Number.EPSILON) * 1000) / 1000;
  renderCart();
}

function changeLineUnit(oldKey, newUnitIdRaw) {
  const oldItem = cart[oldKey];
  if (!oldItem) return;
  const product = POS_PRODUCTS[String(oldItem.productId)];
  if (!product) return;

  const units = getUnitsForProduct(product);
  const targetUnit = units.find(u => String(u.id ?? 'base') === String(newUnitIdRaw));
  if (!targetUnit) return;

  const newFactor = parseFloat(targetUnit.conversion_factor) || 1;
  const newPrice = parseFloat(targetUnit.selling_price) || 0;
  const newKey = makeLineKey(product.id, targetUnit.id);

  if (newKey === oldKey) return;

  const mergeQty = cart[newKey] ? cart[newKey].qty + oldItem.qty : oldItem.qty;
  const usedOther = getProductUsedBaseQty(product.id, oldKey) - (cart[newKey] ? cart[newKey].qty * cart[newKey].conversionFactor : 0);
  if (usedOther + mergeQty * newFactor > product.quantity + 1e-6) {
    flashMsg(`Not enough ${product.unit || 'stock'} for ${mergeQty} × ${targetUnit.name}`);
    renderCart();
    return;
  }

  delete cart[oldKey];
  cart[newKey] = {
    key: newKey,
    productId: product.id,
    name: product.name,
    baseUnit: product.unit || '',
    allowDecimal: Boolean(product.allow_decimal),
    stockQty: product.quantity,
    sellingUnitId: targetUnit.id,
    unitName: targetUnit.name,
    conversionFactor: newFactor,
    price: newPrice,
    qty: mergeQty,
  };
  renderCart();
}

function removeItem(lineKey) {
  delete cart[lineKey];
  renderCart();
}

function voidCart() {
  if (Object.keys(cart).length === 0) return;
  if (!confirm('Void this sale?')) return;
  cart = {};
  renderCart();
}

/* ─── Render cart ─────────────────────────── */
function renderCart() {
  const items           = Object.entries(cart);
  const emptyEl         = document.getElementById('cart-empty');
  const itemsEl         = document.getElementById('cart-items');
  const totalQtyEl      = document.getElementById('total-qty');
  const totalAmtEl      = document.getElementById('total-amount');
  const chargeBtn       = document.getElementById('btn-charge');
  const mobileChargeBtn = document.getElementById('btn-charge-mobile');

  emptyEl.style.display = items.length ? 'none' : 'flex';

  let totalQty = 0;
  let totalAmt = 0;

  itemsEl.innerHTML = '';

  items.forEach(([key, item]) => {
    totalQty += item.qty;
    totalAmt += item.price * item.qty;
    const deductBase = Math.round((item.qty * item.conversionFactor + Number.EPSILON) * 1000) / 1000;

    const row = document.createElement('div');
    row.className = 'cart-item';

    const top = document.createElement('div');
    top.className = 'ci-top';

    const nameSpan = document.createElement('span');
    nameSpan.className = 'ci-name';
    nameSpan.title = item.name;
    nameSpan.textContent = item.name;
    top.appendChild(nameSpan);

    const product = POS_PRODUCTS[String(item.productId)];
    const units = product ? getUnitsForProduct(product) : [];
    if (units.length > 1) {
      const unitSelect = document.createElement('select');
      unitSelect.className = 'ci-unit-select';
      unitSelect.setAttribute('aria-label', `Selling unit for ${item.name}`);
      units.forEach(u => {
        const opt = document.createElement('option');
        opt.value = u.id !== null && u.id !== undefined ? String(u.id) : 'base';
        opt.textContent = `${u.name} (${fmt(parseFloat(u.selling_price))})`;
        if (String(u.id ?? 'base') === String(item.sellingUnitId ?? 'base')) {
          opt.selected = true;
        }
        unitSelect.appendChild(opt);
      });
      unitSelect.addEventListener('change', () => changeLineUnit(key, unitSelect.value));
      top.appendChild(unitSelect);
    } else {
      const pill = document.createElement('span');
      pill.className = 'ci-unit-pill';
      pill.textContent = item.unitName;
      top.appendChild(pill);
    }

    const removeBtn = document.createElement('button');
    removeBtn.className = 'ci-remove';
    removeBtn.title = 'Remove';
    removeBtn.innerHTML = '<i class="fa fa-xmark"></i>';
    removeBtn.addEventListener('click', () => removeItem(key));
    top.appendChild(removeBtn);

    row.appendChild(top);

    const bottom = document.createElement('div');
    bottom.className = 'ci-bottom';

    const meta = document.createElement('span');
    meta.className = 'ci-meta';
    meta.textContent = `${fmt(item.price)} · -${formatQty(deductBase)} ${item.baseUnit}`;
    bottom.appendChild(meta);

    const qtyWrap = document.createElement('div');
    qtyWrap.className = 'ci-qty';

    const minusBtn = document.createElement('button');
    minusBtn.className = 'ci-qty-btn';
    minusBtn.textContent = '−';
    minusBtn.addEventListener('click', () => updateQty(key, -1));

    const qtyInput = document.createElement('input');
    qtyInput.type = 'number';
    qtyInput.className = 'ci-qty-input';
    qtyInput.value = item.qty;
    qtyInput.min = item.allowDecimal ? '0.001' : '1';
    qtyInput.step = item.allowDecimal ? 'any' : '1';
    qtyInput.addEventListener('change', () => setLineQty(key, qtyInput.value));

    const plusBtn = document.createElement('button');
    plusBtn.className = 'ci-qty-btn';
    plusBtn.textContent = '+';
    plusBtn.addEventListener('click', () => updateQty(key, 1));

    qtyWrap.appendChild(minusBtn);
    qtyWrap.appendChild(qtyInput);
    qtyWrap.appendChild(plusBtn);
    bottom.appendChild(qtyWrap);

    const subSpan = document.createElement('span');
    subSpan.className = 'ci-subtotal';
    subSpan.textContent = fmt(item.price * item.qty);
    bottom.appendChild(subSpan);

    row.appendChild(bottom);
    itemsEl.appendChild(row);
  });

  totalQtyEl.textContent = formatQty(totalQty);
  totalAmtEl.textContent = fmt(totalAmt);
  chargeBtn.disabled = items.length === 0;
  mobileChargeBtn.disabled = items.length === 0;

  updateCartBadge(totalQty);
  renderQuickAmounts(totalAmt);
  calcChange();
}

/* ─── Payment ─────────────────────────────── */
function setPayment(btn) {
  document.querySelectorAll('.pm-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  paymentMethod = btn.dataset.method;
  const cashWrap = document.getElementById('cash-tendered-wrap');
  cashWrap.style.display = paymentMethod === 'cash' ? 'block' : 'none';
  calcChange();
}

function calcChange() {
  const totalAmt = Object.values(cart).reduce((s, i) => s + i.price * i.qty, 0);
  const paid     = parseFloat(document.getElementById('amount-paid').value) || 0;
  const change   = Math.max(0, paid - totalAmt);
  document.getElementById('change-due').textContent = fmt(change);
}

function renderQuickAmounts(total) {
  const wrap    = document.getElementById('quick-amounts');
  const rounded = [
    Math.ceil(total / 1000)  * 1000,
    Math.ceil(total / 5000)  * 5000,
    Math.ceil(total / 10000) * 10000,
  ];
  const unique = [...new Set(rounded)].slice(0, 3);
  wrap.innerHTML = unique.map(amt =>
    `<button class="quick-amt-btn" onclick="setTendered(${amt})">${fmtShort(amt)}</button>`
  ).join('');
}

function setTendered(amount) {
  document.getElementById('amount-paid').value = amount;
  calcChange();
}

/* ─── Process sale ────────────────────────── */
async function processSale() {
  const items = Object.values(cart).map(item => ({
    product_id:      item.productId,
    quantity:        item.qty,
    selling_unit_id: item.sellingUnitId,
  }));

  if (items.length === 0) return;

  const amountPaid = paymentMethod === 'cash'
    ? (parseFloat(document.getElementById('amount-paid').value) || 0)
    : Object.values(cart).reduce((s, i) => s + i.price * i.qty, 0);

  showOverlay('Processing sale…');

  try {
    const res  = await fetch(PROCESS_URL, {
      method:  'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken':  CSRF,
      },
      body: JSON.stringify({
        items,
        payment_method: paymentMethod,
        amount_paid:    amountPaid,
      }),
    });

    const data = await res.json();

    if (data.success) {
      showOverlay(`Sale complete! Change: ${fmt(data.change)}`);
      setTimeout(() => {
        cart = {};
        renderCart();
        hideOverlay();
        window.location.href = RECEIPT_BASE_URL + data.sale_id + '/';
      }, 1200);
    } else {
      hideOverlay();
      flashMsg(data.error || 'Sale failed.');
    }
  } catch (err) {
    hideOverlay();
    flashMsg('Network error. Please try again.');
  }
}

/* ─── Product search ──────────────────────── */
let searchTimer;

document.getElementById('search-input').addEventListener('input', function () {
  clearTimeout(searchTimer);
  const q = this.value.trim();
  if (q.length < 1) { closeSearch(); return; }
  searchTimer = setTimeout(() => doSearch(q), 280);
});

document.getElementById('search-input').addEventListener('keydown', function (e) {
  if (e.key === 'Escape') closeSearch();
});

document.addEventListener('click', function (e) {
  if (!e.target.closest('.pos-search-bar')) closeSearch();
});

async function doSearch(q) {
  try {
    const res  = await fetch(`${SEARCH_URL}?q=${encodeURIComponent(q)}`);
    const data = await res.json();
    renderSearchResults(data.results);
  } catch { /* silent */ }
}

function renderSearchResults(results) {
  const box = document.getElementById('search-results');
  box.innerHTML = '';
  if (!results.length) {
    const emptyItem = document.createElement('div');
    emptyItem.className = 'search-result-item';
    const emptyName = document.createElement('span');
    emptyName.className = 'sr-name';
    emptyName.style.color = '#555';
    emptyName.textContent = 'No results';
    emptyItem.appendChild(emptyName);
    box.appendChild(emptyItem);
  } else {
    results.forEach(p => {
      POS_PRODUCTS[String(p.id)] = p;
      const item = document.createElement('div');
      item.className = 'search-result-item';
      item.addEventListener('click', () => {
        closeSearch();
        selectProduct(p.id);
      });

      const nameEl = document.createElement('span');
      nameEl.className = 'sr-name';
      nameEl.textContent = p.name;

      const priceEl = document.createElement('span');
      priceEl.className = 'sr-price';
      priceEl.textContent = `${fmt(p.price)} / ${p.unit || ''}`;

      const qtyEl = document.createElement('span');
      qtyEl.className = 'sr-qty';
      qtyEl.textContent = `${p.display_quantity || p.quantity} ${p.unit || ''} left`;

      item.appendChild(nameEl);
      item.appendChild(priceEl);
      item.appendChild(qtyEl);
      box.appendChild(item);
    });
  }
  box.classList.add('open');
}

function closeSearch() {
  document.getElementById('search-results').classList.remove('open');
  document.getElementById('search-input').value = '';
}

/* ─── Helpers ─────────────────────────────── */
function formatQty(val) {
  const n = Math.round((Number(val) + Number.EPSILON) * 1000) / 1000;
  return Number.isInteger(n) ? String(n) : String(n);
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function fmt(n) {
  return 'TZS ' + Math.round(n).toLocaleString('en-TZ');
}

function fmtShort(n) {
  if (n >= 1000000) return (n / 1000000).toFixed(1) + 'M';
  if (n >= 1000)    return (n / 1000).toFixed(0) + 'k';
  return n.toString();
}

function flashMsg(msg) {
  const el = document.createElement('div');
  el.textContent = msg;
  el.style.cssText = `
    position:fixed;bottom:80px;left:50%;transform:translateX(-50%);
    background:#1a1a1a;border:1px solid #ef4444;color:#ef4444;
    padding:8px 18px;border-radius:8px;font-size:12px;z-index:999;
    font-family:inherit;white-space:nowrap;`;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 2500);
}

function flashTile(id) {
  const tile = document.querySelector(`.product-tile[data-id="${id}"]`);
  if (!tile) return;
  tile.style.borderColor = '#4ade80';
  setTimeout(() => tile.style.borderColor = '', 300);
}

function showOverlay(msg) {
  document.getElementById('overlay-msg').textContent = msg;
  document.getElementById('overlay').style.display   = 'flex';
}

function hideOverlay() {
  document.getElementById('overlay').style.display = 'none';
}

/* ─── Init ────────────────────────────────── */
renderCart();
