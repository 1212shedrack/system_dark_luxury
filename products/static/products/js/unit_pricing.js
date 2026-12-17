(function () {
  const form = document.getElementById('product-form');
  if (!form) return;

  const unitEl = document.getElementById('id_unit');
  const priceEl = document.getElementById('id_price');
  const costEl = document.getElementById('id_cost_price');
  const qtyEl = document.getElementById('id_quantity');
  const purchaseQtyEl = document.getElementById('id_purchase_quantity');
  const purchaseUnitEl = document.getElementById('id_purchase_unit');
  const purchaseFactorEl = document.getElementById('id_purchase_conversion_factor');
  const purchaseTotalCostEl = document.getElementById('id_total_purchase_cost');
  const purchaseDatalist = document.getElementById('purchase-unit-suggestions');
  const hiddenUnitsEl = document.getElementById('id_selling_units_json');
  const tbody = document.getElementById('selling-units-tbody');
  const emptyBox = document.getElementById('selling-units-empty');
  const loadPresetsBtn = document.getElementById('btn-load-presets');
  const addUnitBtn = document.getElementById('btn-add-selling-unit');

  const sumBaseUnitsEl = document.getElementById('ps-base-units');
  const sumUnitCostEl = document.getElementById('ps-unit-cost');
  const sumBaseMarginEl = document.getElementById('ps-base-margin');

  const presetsData = JSON.parse(document.getElementById('selling-unit-presets-data')?.textContent || '{}');
  const purchaseSuggestionsData = JSON.parse(document.getElementById('purchase-unit-suggestions-data')?.textContent || '{}');
  const existingUnits = JSON.parse(document.getElementById('existing-selling-units-data')?.textContent || '[]');
  const configEl = document.getElementById('unit-pricing-config');
  const isAdmin = configEl?.dataset.isAdmin === 'true';
  const isEdit = configEl?.dataset.isEdit === 'true';

  let sellingUnits = Array.isArray(existingUnits) ? existingUnits.map(normalizeRow) : [];
  let userEditedQtyManually = isEdit;

  function normalizeRow(u) {
    return {
      id: u.id || null,
      name: String(u.name || '').trim(),
      conversion_factor: String(u.conversion_factor || '1'),
      selling_price: u.selling_price !== undefined && u.selling_price !== null ? String(u.selling_price) : '',
      calculated_selling_price: u.calculated_selling_price !== undefined ? String(u.calculated_selling_price) : '',
      is_price_overridden: Boolean(u.is_price_overridden),
      is_active: u.is_active !== false,
      is_default: Boolean(u.is_default),
    };
  }

  function toNum(val, fallback = 0) {
    const n = parseFloat(val);
    return Number.isFinite(n) ? n : fallback;
  }

  function roundMoney(n) {
    return Math.round((n + Number.EPSILON) * 100) / 100;
  }

  function roundCost(n) {
    return Math.round((n + Number.EPSILON) * 10000) / 10000;
  }

  function fmtTzs(n) {
    if (n === null || n === undefined || !Number.isFinite(n)) return '—';
    return 'TZS ' + Math.round(n).toLocaleString('en-US');
  }

  function fmtCost(n) {
    if (n === null || n === undefined || !Number.isFinite(n)) return '—';
    const rounded = roundMoney(n);
    return 'TZS ' + rounded.toLocaleString('en-US', { maximumFractionDigits: 2 });
  }

  function getBasePrice() {
    return Math.max(0, toNum(priceEl?.value, 0));
  }

  function getBaseCost() {
    if (!costEl) return null;
    const raw = String(costEl.value || '').trim();
    if (raw === '') return null;
    const v = parseFloat(raw);
    return Number.isFinite(v) && v >= 0 ? v : null;
  }

  function refreshPurchaseSuggestions() {
    if (!purchaseDatalist || !unitEl) return;
    const baseUnit = unitEl.value || 'piece';
    const list = purchaseSuggestionsData[baseUnit] || [];
    purchaseDatalist.innerHTML = '';
    list.forEach(item => {
      const opt = document.createElement('option');
      opt.value = item.value;
      opt.label = item.label;
      opt.dataset.factor = item.factor;
      purchaseDatalist.appendChild(opt);
    });
  }

  function maybeMatchPurchaseFactor() {
    if (!purchaseUnitEl || !purchaseFactorEl || !unitEl) return;
    const baseUnit = unitEl.value || 'piece';
    const list = purchaseSuggestionsData[baseUnit] || [];
    const val = purchaseUnitEl.value.trim().toLowerCase();
    const match = list.find(item => item.value.toLowerCase() === val);
    if (match && match.factor) {
      purchaseFactorEl.value = match.factor;
      recalcFromPurchase();
    }
  }

  function recalcFromPurchase() {
    if (!purchaseQtyEl || !purchaseTotalCostEl) return;
    const baseUnit = unitEl?.value || 'piece';
    const pQty = parseFloat(purchaseQtyEl.value);
    const factor = parseFloat(purchaseFactorEl?.value || '1');
    const totalCost = parseFloat(purchaseTotalCostEl.value);

    const hasQty = Number.isFinite(pQty) && pQty > 0 && Number.isFinite(factor) && factor > 0;
    const baseUnits = hasQty ? Math.round((pQty * factor + Number.EPSILON) * 1000) / 1000 : null;

    if (sumBaseUnitsEl) {
      sumBaseUnitsEl.textContent = baseUnits !== null ? `${baseUnits} ${baseUnit}` : `0 ${baseUnit}`;
    }

    if (baseUnits !== null && !isEdit && qtyEl && !userEditedQtyManually) {
      qtyEl.value = baseUnits;
    }

    if (baseUnits !== null && baseUnits > 0 && Number.isFinite(totalCost) && totalCost >= 0) {
      const costPerBase = roundCost(totalCost / baseUnits);
      if (costEl) {
        costEl.value = costPerBase % 1 === 0 ? String(costPerBase) : costPerBase.toFixed(2);
      }
      if (sumUnitCostEl) {
        sumUnitCostEl.textContent = fmtCost(costPerBase) + ` / ${baseUnit}`;
      }
    } else if (sumUnitCostEl) {
      const curCost = getBaseCost();
      sumUnitCostEl.textContent = curCost !== null ? fmtCost(curCost) + ` / ${baseUnit}` : '—';
    }

    updateBaseMarginSummary();
    recalcAllSellingUnits();
  }

  function updateBaseMarginSummary() {
    if (!sumBaseMarginEl) return;
    const basePrice = getBasePrice();
    const baseCost = getBaseCost();
    if (baseCost === null) {
      sumBaseMarginEl.textContent = '—';
      sumBaseMarginEl.className = 'ps-val';
      return;
    }
    const margin = roundMoney(basePrice - baseCost);
    sumBaseMarginEl.textContent = fmtTzs(margin);
    sumBaseMarginEl.className = 'ps-val ' + (margin >= 0 ? 'profit-pos' : 'profit-neg');
  }

  function recalcRowData(row) {
    const basePrice = getBasePrice();
    const baseCost = getBaseCost();
    const factor = Math.max(0, toNum(row.conversion_factor, 0));
    const calcPrice = roundMoney(basePrice * factor);
    row.calculated_selling_price = String(calcPrice);
    if (!row.is_price_overridden) {
      row.selling_price = String(calcPrice);
    }
    const effPrice = toNum(row.selling_price, calcPrice);
    const unitCost = baseCost !== null ? roundCost(baseCost * factor) : null;
    const profit = unitCost !== null ? roundMoney(effPrice - unitCost) : null;
    return { calcPrice, effPrice, unitCost, profit };
  }

  function syncHiddenInput() {
    if (!hiddenUnitsEl) return;
    const clean = sellingUnits
      .filter(u => u.name.trim() !== '')
      .map(u => ({
        id: u.id,
        name: u.name.trim(),
        conversion_factor: u.conversion_factor,
        selling_price: u.selling_price,
        is_price_overridden: isAdmin ? Boolean(u.is_price_overridden) : false,
        is_active: Boolean(u.is_active),
        is_default: Boolean(u.is_default),
      }));
    hiddenUnitsEl.value = JSON.stringify(clean);
  }

  function renderSellingUnitsTable() {
    if (!tbody) return;
    if (sellingUnits.length === 0) {
      tbody.innerHTML = '';
      if (emptyBox) emptyBox.style.display = 'block';
      syncHiddenInput();
      return;
    }
    if (emptyBox) emptyBox.style.display = 'none';

    tbody.innerHTML = '';
    sellingUnits.forEach((row, index) => {
      const { calcPrice, effPrice, unitCost, profit } = recalcRowData(row);
      const tr = document.createElement('tr');

      // Unit Name
      const tdName = document.createElement('td');
      const nameInput = document.createElement('input');
      nameInput.type = 'text';
      nameInput.value = row.name;
      nameInput.placeholder = 'e.g. 250 g';
      nameInput.addEventListener('input', () => {
        row.name = nameInput.value;
        syncHiddenInput();
      });
      tdName.appendChild(nameInput);
      tr.appendChild(tdName);

      // Conversion Factor
      const tdFactor = document.createElement('td');
      const factorInput = document.createElement('input');
      factorInput.type = 'number';
      factorInput.step = 'any';
      factorInput.min = '0.000001';
      factorInput.value = row.conversion_factor;
      factorInput.style.width = '90px';
      factorInput.addEventListener('input', () => {
        row.conversion_factor = factorInput.value;
        updateRowCells(tr, row);
        syncHiddenInput();
      });
      tdFactor.appendChild(factorInput);
      tr.appendChild(tdFactor);

      // Buying Cost (Admin only)
      if (isAdmin) {
        const tdCost = document.createElement('td');
        tdCost.className = 'unit-cost-val';
        tdCost.dataset.role = 'unit-cost';
        tdCost.textContent = unitCost !== null ? fmtCost(unitCost) : '—';
        tr.appendChild(tdCost);
      }

      // Auto Price
      const tdAuto = document.createElement('td');
      tdAuto.className = 'unit-cost-val';
      tdAuto.dataset.role = 'auto-price';
      tdAuto.textContent = fmtTzs(calcPrice);
      tr.appendChild(tdAuto);

      // Selling Price (editable for Admin; auto-readout for Cashier)
      const tdSell = document.createElement('td');
      const cellWrap = document.createElement('div');
      cellWrap.className = 'unit-price-cell';

      const priceRow = document.createElement('div');
      priceRow.className = 'unit-price-row';

      const sellInput = document.createElement('input');
      sellInput.type = 'number';
      sellInput.step = '0.01';
      sellInput.min = '0';
      sellInput.value = effPrice;
      sellInput.style.width = '110px';
      sellInput.readOnly = !isAdmin;
      if (isAdmin) {
        sellInput.addEventListener('input', () => {
          row.selling_price = sellInput.value;
          const typed = roundMoney(toNum(sellInput.value, 0));
          const autoP = roundMoney(toNum(row.calculated_selling_price, 0));
          row.is_price_overridden = Math.abs(typed - autoP) > 0.009;
          updateRowCells(tr, row, { skipSellInput: true });
          syncHiddenInput();
        });
      }
      priceRow.appendChild(sellInput);

      const resetBtn = document.createElement('button');
      resetBtn.type = 'button';
      resetBtn.className = 'btn-unit-reset';
      resetBtn.title = 'Reset to automatic price';
      resetBtn.innerHTML = '<i class="fa-solid fa-rotate-left"></i>';
      resetBtn.style.display = (isAdmin && row.is_price_overridden) ? 'inline-flex' : 'none';
      resetBtn.dataset.role = 'reset-btn';
      resetBtn.addEventListener('click', () => {
        row.is_price_overridden = false;
        updateRowCells(tr, row);
        syncHiddenInput();
      });
      priceRow.appendChild(resetBtn);
      cellWrap.appendChild(priceRow);

      const badge = document.createElement('span');
      badge.dataset.role = 'override-badge';
      badge.className = row.is_price_overridden ? 'override-badge' : 'auto-badge';
      badge.textContent = row.is_price_overridden ? 'Manual Override' : 'Auto';
      cellWrap.appendChild(badge);

      tdSell.appendChild(cellWrap);
      tr.appendChild(tdSell);

      // Expected Profit (Admin only)
      if (isAdmin) {
        const tdProfit = document.createElement('td');
        tdProfit.dataset.role = 'unit-profit';
        tdProfit.className = 'unit-profit-val ' + (profit !== null && profit < 0 ? 'neg' : 'pos');
        tdProfit.textContent = profit !== null ? fmtTzs(profit) : '—';
        tr.appendChild(tdProfit);
      }

      // Active toggle
      const tdActive = document.createElement('td');
      const activeCb = document.createElement('input');
      activeCb.type = 'checkbox';
      activeCb.checked = row.is_active;
      activeCb.style.accentColor = '#d4a94a';
      activeCb.style.width = '16px';
      activeCb.style.height = '16px';
      activeCb.addEventListener('change', () => {
        row.is_active = activeCb.checked;
        syncHiddenInput();
      });
      tdActive.appendChild(activeCb);
      tr.appendChild(tdActive);

      // Remove
      const tdActions = document.createElement('td');
      const delBtn = document.createElement('button');
      delBtn.type = 'button';
      delBtn.className = 'btn-unit-del';
      delBtn.title = 'Remove unit';
      delBtn.innerHTML = '<i class="fa-regular fa-trash-can"></i>';
      delBtn.addEventListener('click', () => {
        sellingUnits.splice(index, 1);
        renderSellingUnitsTable();
      });
      tdActions.appendChild(delBtn);
      tr.appendChild(tdActions);

      tbody.appendChild(tr);
    });

    syncHiddenInput();
  }

  function updateRowCells(tr, row, opts = {}) {
    const { calcPrice, effPrice, unitCost, profit } = recalcRowData(row);
    const costCell = tr.querySelector('[data-role="unit-cost"]');
    if (costCell) costCell.textContent = unitCost !== null ? fmtCost(unitCost) : '—';

    const autoCell = tr.querySelector('[data-role="auto-price"]');
    if (autoCell) autoCell.textContent = fmtTzs(calcPrice);

    if (!opts.skipSellInput) {
      const sellInput = tr.querySelector('.unit-price-row input[type="number"]');
      if (sellInput) sellInput.value = effPrice;
    }

    const resetBtn = tr.querySelector('[data-role="reset-btn"]');
    if (resetBtn) {
      resetBtn.style.display = (isAdmin && row.is_price_overridden) ? 'inline-flex' : 'none';
    }

    const badge = tr.querySelector('[data-role="override-badge"]');
    if (badge) {
      badge.className = row.is_price_overridden ? 'override-badge' : 'auto-badge';
      badge.textContent = row.is_price_overridden ? 'Manual Override' : 'Auto';
    }

    const profitCell = tr.querySelector('[data-role="unit-profit"]');
    if (profitCell) {
      profitCell.textContent = profit !== null ? fmtTzs(profit) : '—';
      profitCell.className = 'unit-profit-val ' + (profit !== null && profit < 0 ? 'neg' : 'pos');
    }
  }

  function recalcAllSellingUnits() {
    if (!tbody) return;
    const rows = tbody.querySelectorAll('tr');
    sellingUnits.forEach((row, idx) => {
      if (rows[idx]) {
        updateRowCells(rows[idx], row);
      } else {
        recalcRowData(row);
      }
    });
    syncHiddenInput();
  }

  function loadPresetsForUnit(baseUnit, replaceExisting = false) {
    const presets = presetsData[baseUnit] || presetsData['piece'] || [];
    if (replaceExisting) {
      sellingUnits = presets.map(p => normalizeRow({
        name: p.name,
        conversion_factor: p.conversion_factor,
        is_active: true,
        is_default: p.is_default,
        is_price_overridden: false,
      }));
    } else {
      const existingNames = new Set(sellingUnits.map(u => u.name.toLowerCase()));
      presets.forEach(p => {
        if (!existingNames.has(p.name.toLowerCase())) {
          sellingUnits.push(normalizeRow({
            name: p.name,
            conversion_factor: p.conversion_factor,
            is_active: true,
            is_default: p.is_default,
            is_price_overridden: false,
          }));
        }
      });
    }
    renderSellingUnitsTable();
  }

  // Event listeners
  if (qtyEl) {
    qtyEl.addEventListener('input', () => {
      userEditedQtyManually = true;
    });
  }

  if (unitEl) {
    unitEl.addEventListener('change', () => {
      refreshPurchaseSuggestions();
      recalcFromPurchase();
      if (!isEdit) {
        const hasOverrides = sellingUnits.some(u => u.is_price_overridden);
        if (!hasOverrides) {
          loadPresetsForUnit(unitEl.value || 'piece', true);
        }
      }
    });
  }

  if (purchaseUnitEl) {
    purchaseUnitEl.addEventListener('change', maybeMatchPurchaseFactor);
  }
  [purchaseQtyEl, purchaseFactorEl, purchaseTotalCostEl].forEach(el => {
    if (el) el.addEventListener('input', recalcFromPurchase);
  });

  if (priceEl) {
    priceEl.addEventListener('input', () => {
      updateBaseMarginSummary();
      recalcAllSellingUnits();
    });
  }

  if (costEl) {
    costEl.addEventListener('input', () => {
      updateBaseMarginSummary();
      recalcAllSellingUnits();
    });
  }

  if (loadPresetsBtn) {
    loadPresetsBtn.addEventListener('click', () => {
      loadPresetsForUnit(unitEl?.value || 'piece', sellingUnits.length === 0);
    });
  }

  if (addUnitBtn) {
    addUnitBtn.addEventListener('click', () => {
      sellingUnits.push(normalizeRow({
        name: '',
        conversion_factor: '1',
        is_active: true,
        is_default: sellingUnits.length === 0,
        is_price_overridden: false,
      }));
      renderSellingUnitsTable();
    });
  }

  form.addEventListener('submit', () => {
    syncHiddenInput();
  });

  // Initial setup
  refreshPurchaseSuggestions();
  if (!isEdit && sellingUnits.length === 0 && unitEl) {
    loadPresetsForUnit(unitEl.value || 'piece', true);
  } else {
    renderSellingUnitsTable();
  }
  recalcFromPurchase();
  updateBaseMarginSummary();
})();
