/**
 * ShopScope - Dynamic Multi-Retailer Product Explorer & Comparison Engine
 * Supports real-time cross-store querying, pagination (Load More),
 * Indian Numbering System formatting, store links, and category compatibility locking.
 */

document.addEventListener('DOMContentLoaded', () => {
  // DOM Elements
  const searchInput = document.getElementById('searchInput');
  const categoryList = document.getElementById('categoryFilterList');
  const subcategorySelect = document.getElementById('subcategorySelect');
  const minPriceInput = document.getElementById('minPriceInput');
  const maxPriceInput = document.getElementById('maxPriceInput');
  const priceSlider = document.getElementById('priceSlider');
  const sliderDisplay = document.getElementById('sliderValueDisplay');
  const ratingOptions = document.getElementById('ratingFilterOptions');
  const sortSelect = document.getElementById('sortSelect');
  const clearFiltersBtn = document.getElementById('clearFiltersBtn');
  const productGrid = document.getElementById('productGrid');
  const resultsCount = document.getElementById('resultsCount');
  const activeTagsContainer = document.getElementById('activeTagsContainer');
  const loadMoreContainer = document.getElementById('loadMoreContainer');
  const loadMoreBtn = document.getElementById('loadMoreBtn');
  const loadMoreSpinner = document.getElementById('loadMoreSpinner');
  const loadMoreText = document.getElementById('loadMoreText');
  const searchLoadingIndicator = document.getElementById('searchLoadingIndicator');

  const isSampleCatalog = window.location.pathname.includes('/sample-products');

  let activeCategory = 'all';
  let activeSubcategory = 'all';
  let activeBrand = 'all';
  let activeRetailer = 'all';
  let activeSource = isSampleCatalog ? 'demo' : 'verified';
  let activeRating = '';
  let currentPage = 1;
  let hasMorePages = false;
  let searchDebounceTimer = null;
  let priceDebounceTimer = null;

  // Initialize state from existing active elements or URL params
  function initFiltersFromURL() {
    const params = new URLSearchParams(window.location.search);
    if (searchInput && params.has('q')) {
      searchInput.value = params.get('q');
    }
    if (params.has('category')) {
      activeCategory = params.get('category');
      updateCategoryUI(activeCategory);
    }
    if (params.has('subcategory') && subcategorySelect) {
      activeSubcategory = params.get('subcategory');
      subcategorySelect.value = activeSubcategory;
    }
    if (params.has('brand')) {
      activeBrand = params.get('brand');
      const brandRadio = document.querySelector(`input[name="brand_filter"][value="${CSS.escape(activeBrand)}"]`);
      if (brandRadio) brandRadio.checked = true;
    }
    if (params.has('retailer')) {
      activeRetailer = params.get('retailer');
      const retRadio = document.querySelector(`input[name="retailer_filter"][value="${CSS.escape(activeRetailer)}"]`);
      if (retRadio) retRadio.checked = true;
    }
    if (minPriceInput && params.has('min_price')) {
      minPriceInput.value = params.get('min_price');
    }
    if (params.has('max_price')) {
      const p = params.get('max_price');
      if (maxPriceInput) maxPriceInput.value = p;
      if (priceSlider) {
        priceSlider.value = p;
        if (sliderDisplay) sliderDisplay.textContent = `Max: ₹${Number(p).toLocaleString('en-IN')}`;
      }
    }
    if (params.has('min_rating')) {
      activeRating = params.get('min_rating');
      updateRatingUI(activeRating);
    }
    if (sortSelect && params.has('sort')) {
      sortSelect.value = params.get('sort');
    }
  }

  function updateCategoryUI(category) {
    if (!categoryList) return;
    const options = categoryList.querySelectorAll('.category-option');
    options.forEach(opt => {
      const catVal = opt.getAttribute('data-category');
      if (catVal === category) {
        opt.classList.add('active');
      } else {
        opt.classList.remove('active');
      }
    });

    if (subcategorySelect) {
      const opts = subcategorySelect.querySelectorAll('option');
      opts.forEach(opt => {
        if (opt.value === 'all') return;
        const catSlug = opt.getAttribute('data-cat-slug');
        if (category === 'all' || !catSlug || catSlug === category) {
          opt.style.display = '';
        } else {
          opt.style.display = 'none';
        }
      });
    }
  }

  function updateRatingUI(rating) {
    if (!ratingOptions) return;
    const btns = ratingOptions.querySelectorAll('.rating-btn');
    btns.forEach(btn => {
      const r = btn.getAttribute('data-rating');
      if (r === rating) {
        btn.classList.add('active');
      } else {
        btn.classList.remove('active');
      }
    });
  }

  // Fetch products from backend API (Multi-Retailer for /products, Catalog for /sample-products)
  async function fetchProducts(append = false) {
    if (!append) {
      currentPage = 1;
    }

    const query = searchInput ? searchInput.value.trim() : '';
    const minPrice = minPriceInput ? minPriceInput.value.trim() : '';
    const maxPrice = maxPriceInput ? maxPriceInput.value.trim() : '';
    const sort = sortSelect ? sortSelect.value : 'featured';

    const params = new URLSearchParams();
    if (query) params.set('q', query);
    if (activeCategory && activeCategory !== 'all') params.set('category', activeCategory);
    if (activeSubcategory && activeSubcategory !== 'all') params.set('subcategory', activeSubcategory);
    if (activeBrand && activeBrand !== 'all') params.set('brand', activeBrand);
    if (activeRetailer && activeRetailer !== 'all') params.set('retailers', activeRetailer);
    if (minPrice) params.set('min_price', minPrice);
    if (maxPrice) params.set('max_price', maxPrice);
    if (activeRating) params.set('min_rating', activeRating);
    if (sort && sort !== 'featured') params.set('sort', sort);
    params.set('page', currentPage);
    params.set('limit', 12);

    // Sync URL without refreshing
    const newURL = `${window.location.pathname}${params.toString() ? '?' + params.toString() : ''}`;
    window.history.replaceState({}, '', newURL);

    // Render active filter pills
    renderActiveFilterTags(query, activeCategory, activeSubcategory, activeBrand, activeRetailer, minPrice, maxPrice, activeRating);

    // Loading indicator state
    if (productGrid && !append) productGrid.style.opacity = '0.6';
    if (searchLoadingIndicator && !append) searchLoadingIndicator.style.display = 'block';

    const endpoint = isSampleCatalog ? `/api/products?source=demo&${params.toString()}` : `/api/retailers/search?${params.toString()}`;

    try {
      const res = await fetch(endpoint);
      if (!res.ok) throw new Error('Network error fetching products');
      const data = await res.json();

      const items = data.results || data.products || [];
      const totalCount = data.total_count !== undefined ? data.total_count : (data.count || items.length);
      hasMorePages = Boolean(data.has_more);

      renderProducts(items, totalCount, append);
      updateLoadMoreVisibility();

      // Update multi-store breakdown and cache indicator
      if (data.retailer_counts) {
        updateRetailerSummaryBar(data.retailer_counts, data.retailer_statuses, data.from_cache);
      }
    } catch (err) {
      console.error('Failed to load products:', err);
      if (productGrid && !append) {
        productGrid.innerHTML = `
          <div class="empty-state">
            <div class="empty-icon"><i class="fa-solid fa-triangle-exclamation" style="color: #ef4444;"></i></div>
            <h3 class="empty-title">Error Loading Products</h3>
            <p class="empty-desc">Could not connect to retailer feed endpoint. Please verify server status.</p>
          </div>
        `;
      }
    } finally {
      if (productGrid) productGrid.style.opacity = '1';
      if (searchLoadingIndicator) searchLoadingIndicator.style.display = 'none';
    }
  }

  function updateLoadMoreVisibility() {
    if (!loadMoreContainer) return;
    if (hasMorePages && !isSampleCatalog) {
      loadMoreContainer.style.display = 'block';
    } else {
      loadMoreContainer.style.display = 'none';
    }
  }

  // Render product cards into grid
  function renderProducts(products, count, append = false) {
    if (resultsCount) {
      const label = isSampleCatalog ? 'sample items' : 'verified multi-retailer products';
      resultsCount.innerHTML = `Showing <strong>${count}</strong> ${label}`;
    }

    if (!append && (!products || products.length === 0)) {
      productGrid.innerHTML = `
        <div class="empty-state">
          <div class="empty-icon"><i class="fa-solid fa-box-open"></i></div>
          <h3 class="empty-title">No products match your criteria</h3>
          <p class="empty-desc">Try clearing filters or searching for different terms (e.g. iPhone, Dell, Sony).</p>
          <button type="button" class="btn btn-secondary btn-sm" id="emptyClearBtn">Clear All Filters</button>
        </div>
      `;
      const emptyBtn = document.getElementById('emptyClearBtn');
      if (emptyBtn) emptyBtn.addEventListener('click', resetAllFilters);
      return;
    }

    const cardsHtml = products.map(p => {
      const ratingRate = parseFloat(p.rating_rate || 4.2);
      const ratingCount = parseInt(p.rating_count || 50);
      const fullStars = Math.floor(ratingRate);
      const hasHalf = (ratingRate % 1) >= 0.5;
      let starStr = '★'.repeat(fullStars) + (hasHalf ? '½' : '');

      const isDemo = Boolean(p.is_demo);
      const sourceBadge = !isDemo
        ? `<span class="badge" style="background: rgba(16, 185, 129, 0.9); color: #fff; font-size: 0.65rem; padding: 2px 6px; border-radius: 4px;" title="Verified live retailer product"><i class="fa-solid fa-circle-check"></i> Verified Store</span>`
        : `<span class="badge" style="background: rgba(100, 116, 139, 0.85); color: #fff; font-size: 0.65rem; padding: 2px 6px; border-radius: 4px;" title="Sample catalog product"><i class="fa-solid fa-flask"></i> Sample Item</span>`;

      const subcatBadge = (p.subcategory_name && p.subcategory_name !== p.category_name)
        ? `<span class="badge" style="background: rgba(14, 165, 233, 0.9); color: #fff; font-size: 0.65rem; border-radius: 4px; padding: 2px 6px;">${escapeHTML(p.subcategory_name)}</span>`
        : '';

      const brandHeader = p.brand
        ? `<div class="card-brand" style="font-size: 0.72rem; font-weight: 700; color: var(--primary); text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 0.2rem;">${escapeHTML(p.brand)}${p.model_number ? ' • ' + escapeHTML(p.model_number) : ''}</div>`
        : '';

      // Price Formatting with INR
      const priceValFormatted = p.selling_price_formatted || p.current_price_formatted || ('₹' + Number(p.selling_price || p.current_price).toLocaleString('en-IN', { minimumFractionDigits: 2 }));
      const mrpFormatted = p.mrp_formatted || (p.mrp ? '₹' + Number(p.mrp).toLocaleString('en-IN', { minimumFractionDigits: 2 }) : null);
      const discount = p.discount_percent || 0;

      const storeName = p.retailer_name || (p.best_deal ? p.best_deal.retailer_name : 'Verified Partner');
      const storeUrl = p.product_url || (p.best_deal ? p.best_deal.product_url : null);
      const isUrlValid = (p.is_valid_url !== false && p.is_valid_url !== 0) && isValidProductUrl(storeUrl, p.retailer_code);

      const bestDealBanner = (storeName && !isDemo)
        ? `<div class="best-deal-pill" style="background: #f0fdf4; border: 1px solid #bbf7d0; color: #166534; font-size: 0.75rem; padding: 0.35rem 0.55rem; border-radius: 6px; margin: 0.4rem 0; display: flex; justify-content: space-between; align-items: center;">
            <span><i class="fa-solid fa-tag" style="color: #16a34a;"></i> From <strong>${priceValFormatted}</strong> on ${escapeHTML(storeName)}</span>
            ${discount > 0 ? `<span class="badge" style="background: #16a34a; color: white; font-size: 0.65rem; padding: 2px 4px;">${Math.round(discount)}% OFF</span>` : ''}
          </div>`
        : '';

      const linkStatus = p.link_status || (p.best_deal ? p.best_deal.link_status : 'unavailable');
      const linkTooltip = p.link_tooltip || (p.best_deal ? p.best_deal.link_tooltip : 'Product link unavailable');

      let visitStoreBtn;
      if (linkStatus === 'variant_mismatch') {
        visitStoreBtn = `<button type="button" class="btn btn-disabled btn-sm store-visit-btn" disabled style="background: #fffbeb; color: #b45309; border: 1px solid #fde68a; font-size: 0.75rem; padding: 0.38rem 0.6rem; cursor: not-allowed; display: inline-flex; align-items: center; justify-content: center; gap: 0.35rem;" title="${escapeHTML(linkTooltip || 'Product Variant Mismatch')}">
            <i class="fa-solid fa-triangle-exclamation"></i> Variant mismatch
          </button>`;
      } else if (isUrlValid && (linkStatus === 'verified_exact' || linkStatus === 'verified')) {
        visitStoreBtn = `<a href="${escapeHTML(storeUrl)}" target="_blank" rel="noopener noreferrer" class="btn btn-primary btn-sm store-visit-btn" style="background: #10b981; border-color: #059669; font-weight: 600; font-size: 0.78rem; padding: 0.38rem 0.6rem; display: inline-flex; align-items: center; justify-content: center; gap: 0.35rem;" title="Visit store listing on ${escapeHTML(storeName)}">
            <i class="fa-solid fa-arrow-up-right-from-square"></i> Visit Store
          </a>`;
      } else {
        visitStoreBtn = `<button type="button" class="btn btn-disabled btn-sm store-visit-btn" disabled style="background: #f1f5f9; color: #94a3b8; border: 1px solid #cbd5e1; font-size: 0.75rem; padding: 0.38rem 0.6rem; cursor: not-allowed; display: inline-flex; align-items: center; justify-content: center; gap: 0.35rem;" title="${escapeHTML(linkTooltip || 'Product link unavailable')}">
            <i class="fa-solid fa-link-slash"></i> Product link unavailable
          </button>`;
      }

      const lastUpdatedRow = p.last_updated
        ? `<div style="font-size: 0.68rem; color: #94a3b8; margin-top: 0.35rem; display: flex; justify-content: space-between;">
             <span><i class="fa-solid fa-store"></i> ${escapeHTML(storeName)}</span>
             <span><i class="fa-solid fa-clock-rotate-left"></i> ${escapeHTML(p.last_updated)}</span>
           </div>`
        : '';

      return `
        <div class="product-card" 
             data-id="${p.product_id}"
             data-category-slug="${escapeHTML(p.category_slug || '')}"
             data-category-name="${escapeHTML(p.category_name || '')}"
             data-subcategory-slug="${escapeHTML(p.subcategory_slug || '')}"
             data-subcategory-name="${escapeHTML(p.subcategory_name || '')}"
             data-brand="${escapeHTML(p.brand || '')}"
             data-title="${escapeHTML(p.title)}">
          <div class="card-img-wrap">
            <div style="position: absolute; top: 8px; left: 8px; display: flex; flex-direction: column; gap: 4px; z-index: 2;">
              <span class="badge badge-primary card-cat-badge" style="text-transform: capitalize;">
                ${escapeHTML(p.category_name || 'Electronics')}
              </span>
              ${subcatBadge}
            </div>

            <div style="position: absolute; top: 8px; right: 8px; z-index: 2;">
              ${sourceBadge}
            </div>

            <a href="/products/${p.product_id}" style="display: flex; align-items: center; justify-content: center; width: 100%; height: 100%; text-decoration: none;">
              <img src="${escapeHTML(p.image_url || p.fallback_image || '/static/images/placeholder.svg')}" 
                   alt="${escapeHTML(p.title)}" 
                   class="card-img" 
                   loading="lazy"
                   onerror="window.handleImageError(this, '${escapeHTML(p.subcategory_slug || p.category_slug || '')}')">
            </a>
          </div>

          <div class="card-body">
            ${brandHeader}
            <h3 class="card-title" title="${escapeHTML(p.title)}">
              <a href="/products/${p.product_id}" style="color: inherit; text-decoration: none;">
                ${escapeHTML(p.title)}
              </a>
            </h3>
            
            <div class="card-rating">
              <span class="stars">${starStr}</span>
              <span class="rating-number">${ratingRate.toFixed(1)}</span>
              <span class="rating-count">(${ratingCount})</span>
            </div>

            ${bestDealBanner}

            <div class="card-footer">
              <div class="price-tag">
                <span class="price-label">Price (INR)</span>
                <span class="price-val">${priceValFormatted}</span>
                ${mrpFormatted && mrpFormatted !== priceValFormatted ? `<span style="font-size: 0.7rem; color: #94a3b8; text-decoration: line-through;">MRP: ${mrpFormatted}</span>` : ''}
              </div>
              <span class="stock-pill stock-in">In Stock</span>
            </div>

            <div class="card-actions" style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.4rem; margin-top: 0.65rem;">
              <a href="/products/${p.product_id}" class="btn btn-secondary btn-sm" style="padding: 0.35rem 0.6rem; font-size: 0.78rem;">
                <i class="fa-solid fa-eye"></i> Details &amp; Stores
              </a>
              <button type="button" class="btn btn-outline btn-sm compare-toggle-btn" 
                      data-id="${p.product_id}" 
                      data-title="${escapeHTML(p.title)}"
                      data-category="${escapeHTML(p.category_slug || '')}"
                      data-subcategory="${escapeHTML(p.subcategory_slug || '')}"
                      data-brand="${escapeHTML(p.brand || '')}"
                      style="padding: 0.35rem 0.6rem; font-size: 0.78rem;">
                <i class="fa-solid fa-code-compare"></i> Compare
              </button>
            </div>

            <div style="display: grid; grid-template-columns: 1fr auto; gap: 0.4rem; margin-top: 0.4rem;">
              ${visitStoreBtn}
              <button type="button" class="btn btn-outline btn-sm price-alert-trigger-btn"
                      data-id="${p.product_id}"
                      data-title="${escapeHTML(p.title)}"
                      data-price="${priceValFormatted}"
                      title="Set Price Drop Alert"
                      style="padding: 0.35rem 0.6rem; color: #d97706; border-color: #fde68a;">
                <i class="fa-solid fa-bell"></i>
              </button>
            </div>

            ${lastUpdatedRow}
          </div>
        </div>
      `;
    }).join('');

    if (append) {
      productGrid.insertAdjacentHTML('beforeend', cardsHtml);
    } else {
      productGrid.innerHTML = cardsHtml;
    }

    updateCardButtonStates();
  }

  // Render clickable filter tag pills
  function renderActiveFilterTags(query, category, subcat, brand, retailer, minP, maxP, rating) {
    if (!activeTagsContainer) return;
    const tags = [];

    if (query) tags.push({ label: `Search: "${query}"`, type: 'search' });
    if (category && category !== 'all') tags.push({ label: `Category: ${category}`, type: 'category' });
    if (subcat && subcat !== 'all') tags.push({ label: `Subcategory: ${subcat}`, type: 'subcategory' });
    if (brand && brand !== 'all') tags.push({ label: `Brand: ${brand}`, type: 'brand' });
    if (retailer && retailer !== 'all') tags.push({ label: `Store: ${retailer}`, type: 'retailer' });
    if (minP) tags.push({ label: `Min: ₹${Number(minP).toLocaleString('en-IN')}`, type: 'min_price' });
    if (maxP) tags.push({ label: `Max: ₹${Number(maxP).toLocaleString('en-IN')}`, type: 'max_price' });
    if (rating) tags.push({ label: `Rating: ${rating}+ ★`, type: 'rating' });

    if (tags.length === 0) {
      activeTagsContainer.innerHTML = '';
      return;
    }

    activeTagsContainer.innerHTML = tags.map(t => `
      <span class="badge badge-info" style="cursor: pointer; padding: 0.25rem 0.5rem; font-size: 0.75rem;" data-tag-type="${t.type}">
        ${escapeHTML(t.label)} <i class="fa-solid fa-xmark" style="margin-left: 4px;"></i>
      </span>
    `).join('') + `
      <button type="button" class="btn btn-sm btn-outline" id="clearAllTagsBtn" style="padding: 0.15rem 0.5rem; font-size: 0.75rem;">
        Clear All
      </button>
    `;

    activeTagsContainer.querySelectorAll('.badge').forEach(badge => {
      badge.addEventListener('click', () => {
        const type = badge.getAttribute('data-tag-type');
        if (type === 'search') searchInput.value = '';
        if (type === 'category') {
          activeCategory = 'all';
          updateCategoryUI('all');
        }
        if (type === 'subcategory') {
          activeSubcategory = 'all';
          if (subcategorySelect) subcategorySelect.value = 'all';
        }
        if (type === 'brand') {
          activeBrand = 'all';
          const r = document.querySelector('input[name="brand_filter"][value="all"]');
          if (r) r.checked = true;
        }
        if (type === 'retailer') {
          activeRetailer = 'all';
          const r = document.querySelector('input[name="retailer_filter"][value="all"]');
          if (r) r.checked = true;
        }
        if (type === 'min_price') minPriceInput.value = '';
        if (type === 'max_price') {
          maxPriceInput.value = '';
          if (priceSlider) priceSlider.value = priceSlider.max;
          if (sliderDisplay) sliderDisplay.textContent = `Max: ₹${Number(priceSlider.max).toLocaleString('en-IN')}`;
        }
        if (type === 'rating') {
          activeRating = '';
          updateRatingUI('');
        }
        fetchProducts();
      });
    });

    const clearAllBtn = document.getElementById('clearAllTagsBtn');
    if (clearAllBtn) clearAllBtn.addEventListener('click', resetAllFilters);
  }

  function resetAllFilters() {
    if (searchInput) searchInput.value = '';
    activeCategory = 'all';
    activeSubcategory = 'all';
    activeBrand = 'all';
    activeRetailer = 'all';
    activeRating = '';

    updateCategoryUI('all');
    if (subcategorySelect) subcategorySelect.value = 'all';

    const bAll = document.querySelector('input[name="brand_filter"][value="all"]');
    if (bAll) bAll.checked = true;

    const rAll = document.querySelector('input[name="retailer_filter"][value="all"]');
    if (rAll) rAll.checked = true;

    if (minPriceInput) minPriceInput.value = '';
    if (maxPriceInput) maxPriceInput.value = '';
    if (priceSlider) {
      priceSlider.value = priceSlider.max;
      if (sliderDisplay) sliderDisplay.textContent = `Max: ₹${Number(priceSlider.max).toLocaleString('en-IN')}`;
    }

    updateRatingUI('');
    if (sortSelect) sortSelect.value = 'featured';

    fetchProducts();
  }

  function escapeHTML(str) {
    if (!str) return '';
    return String(str).replace(/[&<>'"]/g, 
      tag => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[tag] || tag)
    );
  }

  // Event Listeners

  // 1. Keyword Search (Debounced 300ms)
  if (searchInput) {
    searchInput.addEventListener('input', () => {
      clearTimeout(searchDebounceTimer);
      searchDebounceTimer = setTimeout(() => fetchProducts(false), 300);
    });
  }

  // 2. Category selection
  if (categoryList) {
    categoryList.addEventListener('click', (e) => {
      const option = e.target.closest('.category-option');
      if (!option) return;
      activeCategory = option.getAttribute('data-category');
      activeSubcategory = 'all';
      if (subcategorySelect) subcategorySelect.value = 'all';
      updateCategoryUI(activeCategory);
      fetchProducts(false);
    });
  }

  // 3. Subcategory selection
  if (subcategorySelect) {
    subcategorySelect.addEventListener('change', (e) => {
      activeSubcategory = e.target.value;
      fetchProducts(false);
    });
  }

  // 4. Brand radio filters
  document.querySelectorAll('input[name="brand_filter"]').forEach(radio => {
    radio.addEventListener('change', (e) => {
      activeBrand = e.target.value;
      fetchProducts(false);
    });
  });

  // 5. Retailer radio filters
  document.querySelectorAll('input[name="retailer_filter"]').forEach(radio => {
    radio.addEventListener('change', (e) => {
      activeRetailer = e.target.value;
      fetchProducts(false);
    });
  });

  // 6. Price inputs & slider
  if (priceSlider) {
    priceSlider.addEventListener('input', (e) => {
      const val = e.target.value;
      if (maxPriceInput) maxPriceInput.value = val;
      if (sliderDisplay) sliderDisplay.textContent = `Max: ₹${Number(val).toLocaleString('en-IN')}`;
      clearTimeout(priceDebounceTimer);
      priceDebounceTimer = setTimeout(() => fetchProducts(false), 300);
    });
  }

  if (minPriceInput) {
    minPriceInput.addEventListener('input', () => {
      clearTimeout(priceDebounceTimer);
      priceDebounceTimer = setTimeout(() => fetchProducts(false), 350);
    });
  }

  if (maxPriceInput) {
    maxPriceInput.addEventListener('input', (e) => {
      const val = e.target.value;
      if (priceSlider && val) {
        priceSlider.value = val;
        if (sliderDisplay) sliderDisplay.textContent = `Max: ₹${Number(val).toLocaleString('en-IN')}`;
      }
      clearTimeout(priceDebounceTimer);
      priceDebounceTimer = setTimeout(() => fetchProducts(false), 350);
    });
  }

  // 7. Rating filter buttons
  if (ratingOptions) {
    ratingOptions.addEventListener('click', (e) => {
      const btn = e.target.closest('.rating-btn');
      if (!btn) return;
      activeRating = btn.getAttribute('data-rating');
      updateRatingUI(activeRating);
      fetchProducts(false);
    });
  }

  // 8. Sorting dropdown
  if (sortSelect) {
    sortSelect.addEventListener('change', () => fetchProducts(false));
  }

  // 9. Clear all filters button
  if (clearFiltersBtn) {
    clearFiltersBtn.addEventListener('click', resetAllFilters);
  }

  // 10. Load More Button (Pagination)
  if (loadMoreBtn) {
    loadMoreBtn.addEventListener('click', async () => {
      currentPage += 1;
      if (loadMoreSpinner) loadMoreSpinner.classList.remove('d-none');
      if (loadMoreText) loadMoreText.textContent = 'Loading...';
      loadMoreBtn.disabled = true;

      await fetchProducts(true);

      if (loadMoreSpinner) loadMoreSpinner.classList.add('d-none');
      if (loadMoreText) loadMoreText.textContent = 'Load More Products';
      loadMoreBtn.disabled = false;
    });
  }

  // 11. Comparison Dock & Strict Compatibility Engine
  const compareDock = document.getElementById('compareDock');
  const dockCountBadge = document.getElementById('dockCountBadge');
  const dockItemsContainer = document.getElementById('dockItemsContainer');
  const dockCompareNowBtn = document.getElementById('dockCompareNowBtn');
  const dockClearBtn = document.getElementById('dockClearBtn');
  const navCompareBadge = document.getElementById('navCompareBadge');

  let compareItems = JSON.parse(localStorage.getItem('shopscope_compare') || '[]');

  function updateCompareDockUI() {
    if (navCompareBadge) {
      if (compareItems.length > 0) {
        navCompareBadge.textContent = compareItems.length;
        navCompareBadge.style.display = 'inline-block';
      } else {
        navCompareBadge.style.display = 'none';
      }
    }

    if (!compareDock) return;

    if (compareItems.length === 0) {
      compareDock.style.transform = 'translateX(-50%) translateY(130%)';
      return;
    }

    compareDock.style.transform = 'translateX(-50%) translateY(0)';
    if (dockCountBadge) {
      dockCountBadge.textContent = `${compareItems.length}/4`;
    }

    if (dockItemsContainer) {
      dockItemsContainer.innerHTML = compareItems.map(item => `
        <span class="badge" style="background: #334155; color: #f8fafc; font-size: 0.75rem; padding: 0.25rem 0.6rem; display: inline-flex; align-items: center; gap: 0.4rem;">
          ${escapeHTML(item.title.length > 18 ? item.title.substring(0, 18) + '...' : item.title)}
          <i class="fa-solid fa-xmark remove-dock-item" data-id="${item.id}" style="cursor: pointer; color: #94a3b8;"></i>
        </span>
      `).join('');

      dockItemsContainer.querySelectorAll('.remove-dock-item').forEach(el => {
        el.addEventListener('click', (e) => {
          e.stopPropagation();
          const removeId = parseInt(el.getAttribute('data-id'));
          compareItems = compareItems.filter(i => i.id !== removeId);
          localStorage.setItem('shopscope_compare', JSON.stringify(compareItems));
          updateCompareDockUI();
          updateCardButtonStates();
        });
      });
    }

    if (dockCompareNowBtn) {
      const ids = compareItems.map(i => i.id).join(',');
      dockCompareNowBtn.href = `/compare?ids=${ids}`;
    }
  }

  function updateCardButtonStates() {
    const buttons = document.querySelectorAll('.compare-toggle-btn');
    const firstItem = compareItems.length > 0 ? compareItems[0] : null;

    buttons.forEach(btn => {
      const id = parseInt(btn.getAttribute('data-id'));
      const cat = btn.getAttribute('data-category');
      const subcat = btn.getAttribute('data-subcategory');
      const isSelected = compareItems.some(i => i.id === id);

      if (isSelected) {
        btn.classList.remove('btn-outline');
        btn.classList.add('btn-primary');
        btn.disabled = false;
        btn.title = 'Click to remove from comparison';
        btn.innerHTML = '<i class="fa-solid fa-check"></i> Added';
      } else {
        btn.classList.add('btn-outline');
        btn.classList.remove('btn-primary');

        if (firstItem) {
          const isCompatible = (firstItem.category === cat) && 
            (!firstItem.subcategory || !subcat || firstItem.subcategory === subcat);

          if (!isCompatible) {
            btn.disabled = true;
            btn.style.opacity = '0.45';
            btn.title = `Incompatible: Cannot compare ${cat} with ${firstItem.category}`;
            btn.innerHTML = '<i class="fa-solid fa-ban"></i> Incompatible';
          } else {
            btn.disabled = false;
            btn.style.opacity = '1';
            btn.title = 'Add to compare';
            btn.innerHTML = '<i class="fa-solid fa-code-compare"></i> Compare';
          }
        } else {
          btn.disabled = false;
          btn.style.opacity = '1';
          btn.title = 'Add to compare';
          btn.innerHTML = '<i class="fa-solid fa-code-compare"></i> Compare';
        }
      }
    });
  }

  if (productGrid) {
    productGrid.addEventListener('click', (e) => {
      const btn = e.target.closest('.compare-toggle-btn');
      if (!btn) return;

      const id = parseInt(btn.getAttribute('data-id'));
      const title = btn.getAttribute('data-title');
      const category = btn.getAttribute('data-category');
      const subcategory = btn.getAttribute('data-subcategory');
      const index = compareItems.findIndex(i => i.id === id);

      if (index >= 0) {
        compareItems.splice(index, 1);
        if (window.showToast) window.showToast('Removed from comparison.', 'info');
      } else {
        if (compareItems.length > 0) {
          const base = compareItems[0];
          if (base.category !== category) {
            if (window.showToast) {
              window.showToast(`Incompatible: Cannot compare ${category} with ${base.category}. Only same category items can be compared.`, 'error');
            } else {
              alert(`Cannot compare products from different categories (${category} vs ${base.category}).`);
            }
            return;
          }
        }

        if (compareItems.length >= 4) {
          if (window.showToast) window.showToast('You can compare at most 4 products simultaneously.', 'warning');
          return;
        }

        compareItems.push({ id, title, category, subcategory });
        if (window.showToast) window.showToast(`Added "${title.substring(0, 25)}..." to comparison.`, 'success');
      }

      localStorage.setItem('shopscope_compare', JSON.stringify(compareItems));
      updateCompareDockUI();
      updateCardButtonStates();
    });
  }

  if (dockClearBtn) {
    dockClearBtn.addEventListener('click', () => {
      compareItems = [];
      localStorage.removeItem('shopscope_compare');
      updateCompareDockUI();
      updateCardButtonStates();
    });
  }

  // 12. Price Alert Modal Management
  const alertModal = document.getElementById('priceAlertModal');
  const closeAlertModalBtn = document.getElementById('closeAlertModalBtn');
  const cancelAlertModalBtn = document.getElementById('cancelAlertModalBtn');
  const priceAlertForm = document.getElementById('priceAlertForm');
  const alertProductId = document.getElementById('alertProductId');
  const alertProductTitle = document.getElementById('alertProductTitle');
  const alertProductCurrentPrice = document.getElementById('alertProductCurrentPrice');
  const targetPriceInput = document.getElementById('targetPriceInput');

  function openAlertModal(id, title, priceStr) {
    if (!alertModal) return;
    alertProductId.value = id;
    alertProductTitle.textContent = title;
    alertProductCurrentPrice.textContent = `Current Benchmark: ${priceStr}`;
    targetPriceInput.value = '';
    alertModal.style.display = 'flex';
  }

  function closeAlertModal() {
    if (alertModal) alertModal.style.display = 'none';
  }

  if (closeAlertModalBtn) closeAlertModalBtn.addEventListener('click', closeAlertModal);
  if (cancelAlertModalBtn) cancelAlertModalBtn.addEventListener('click', closeAlertModal);

  if (productGrid) {
    productGrid.addEventListener('click', (e) => {
      const alertBtn = e.target.closest('.price-alert-trigger-btn');
      if (!alertBtn) return;
      const id = alertBtn.getAttribute('data-id');
      const title = alertBtn.getAttribute('data-title');
      const price = alertBtn.getAttribute('data-price');
      openAlertModal(id, title, price);
    });
  }

  if (priceAlertForm) {
    priceAlertForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const pId = alertProductId.value;
      const targetPrice = targetPriceInput.value;

      try {
        const res = await fetch('/api/alerts/create', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ product_id: pId, target_price: targetPrice })
        });
        const data = await res.json();
        if (res.ok && data.status === 'success') {
          if (window.showToast) window.showToast('Price alert successfully activated!', 'success');
          closeAlertModal();
        } else if (res.status === 401) {
          if (window.showToast) window.showToast('Please login to set price alerts.', 'warning');
          setTimeout(() => { window.location.href = '/login?next=' + encodeURIComponent(window.location.pathname); }, 1500);
        } else {
          if (window.showToast) window.showToast(data.message || 'Error setting price alert.', 'error');
        }
      } catch (err) {
        console.error('Error creating price alert:', err);
        if (window.showToast) window.showToast('Network error while setting alert.', 'error');
      }
    });
  }

  // Product URL validation with Amazon Error 22 and Croma Mismatch Protection
  function isValidProductUrl(url, retailerCode) {
    if (!url || typeof url !== 'string') return false;
    const trimmed = url.trim();
    if (!trimmed || trimmed === '#' || trimmed === '/') return false;
    try {
      const parsed = new URL(trimmed);
      if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return false;
      const hostname = parsed.hostname.toLowerCase();
      const bareDomains = [
        'amazon.in', 'www.amazon.in',
        'flipkart.com', 'www.flipkart.com',
        'croma.com', 'www.croma.com',
        'reliancedigital.in', 'www.reliancedigital.in'
      ];
      if (bareDomains.includes(hostname) && (parsed.pathname === '/' || parsed.pathname === '')) {
        return false;
      }
      if (parsed.pathname.length <= 1) return false;

      // Reject search landing pages
      if (parsed.pathname === '/search' || parsed.pathname === '/s' || parsed.pathname === '/s/') {
        return false;
      }

      // Amazon Error 22 non-existent ASIN blocklist
      const KNOWN_ERROR_ASINS = ['B0CS6DY7G3'];
      if (hostname.includes('amazon.in')) {
        const asinMatch = parsed.pathname.match(/\/(?:dp|gp\/product)\/([A-Z0-9]{10})/i);
        if (asinMatch) {
          const asin = asinMatch[1].toUpperCase();
          if (KNOWN_ERROR_ASINS.includes(asin)) return false;
        } else {
          return false;
        }
      }

      // Croma & Reliance Digital - partner feeds awaiting authorization (direct links unavailable)
      if (hostname.includes('croma.com') || hostname.includes('reliancedigital.in')) {
        return false;
      }

      return true;
    } catch (e) {
      return false;
    }
  }

  // Update multi-store breakdown chips & live diagnostics
  function updateRetailerSummaryBar(counts, statuses, fromCache) {
    const chipsContainer = document.getElementById('retailerBreakdownChips');
    const cacheBadge = document.getElementById('cacheStatusBadge');

    if (chipsContainer && counts) {
      const retailerNames = {
        amazon_in: 'Amazon India',
        flipkart: 'Flipkart',
        croma: 'Croma',
        reliance_digital: 'Reliance Digital'
      };

      const chipsHtml = Object.entries(counts).map(([code, cnt]) => {
        const name = retailerNames[code] || code;
        const isSelected = (activeRetailer === code);
        return `
          <span class="retailer-summary-chip ${isSelected ? 'active-chip' : ''}" data-retailer="${escapeHTML(code)}" style="background: ${isSelected ? '#e0e7ff' : '#f8fafc'}; border: 1px solid ${isSelected ? '#6366f1' : '#cbd5e1'}; border-radius: 16px; padding: 0.2rem 0.65rem; font-size: 0.75rem; font-weight: 600; color: ${isSelected ? '#4338ca' : '#334155'}; display: inline-flex; align-items: center; gap: 0.35rem; cursor: pointer;" title="Filter by ${escapeHTML(name)}">
            <span>${escapeHTML(name)}:</span>
            <strong style="color: #4f46e5;">${cnt}</strong>
          </span>
        `;
      }).join('');

      chipsContainer.innerHTML = chipsHtml || '<span style="font-size: 0.78rem; color: #64748b;">All partner stores</span>';
      bindRetailerChipEvents();
    }

    if (cacheBadge) {
      if (fromCache) {
        cacheBadge.innerHTML = `<i class="fa-solid fa-database"></i> Cached Query`;
        cacheBadge.style.background = 'rgba(100, 116, 139, 0.15)';
        cacheBadge.style.color = '#475569';
      } else {
        cacheBadge.innerHTML = `<i class="fa-solid fa-bolt"></i> Live Aggregation`;
        cacheBadge.style.background = 'rgba(99, 102, 241, 0.12)';
        cacheBadge.style.color = '#4338ca';
      }
    }
  }

  function bindRetailerChipEvents() {
    const chipsContainer = document.getElementById('retailerBreakdownChips');
    if (!chipsContainer) return;
    chipsContainer.querySelectorAll('.retailer-summary-chip').forEach(chip => {
      chip.addEventListener('click', () => {
        const ret = chip.getAttribute('data-retailer');
        if (activeRetailer === ret) {
          activeRetailer = 'all';
        } else {
          activeRetailer = ret;
        }
        const radio = document.querySelector(`input[name="retailer_filter"][value="${activeRetailer}"]`);
        if (radio) radio.checked = true;
        fetchProducts(false);
      });
    });
  }

  // Initialize
  initFiltersFromURL();
  bindRetailerChipEvents();
  updateCompareDockUI();
  updateCardButtonStates();
  updateLoadMoreVisibility();
});
