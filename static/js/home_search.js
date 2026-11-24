/**
 * ShopScope - Homepage Multi-Store Live Search & Discovery Engine
 */

document.addEventListener('DOMContentLoaded', () => {
  const searchInput = document.getElementById('homeMultiSearchInput');
  const resultsContainer = document.getElementById('multiStoreResultsGrid');
  const countBadge = document.getElementById('multiStoreCountBadge');
  const storeCheckboxes = document.querySelectorAll('.home-store-checkbox');
  const categorySelect = document.getElementById('homeCategorySelect');

  let debounceTimer = null;

  async function performMultiStoreSearch() {
    const q = searchInput ? searchInput.value.trim() : '';
    
    // Collect active store codes
    const activeStores = [];
    storeCheckboxes.forEach(cb => {
      if (cb.checked) activeStores.push(cb.value);
    });

    const params = new URLSearchParams();
    if (q) params.set('q', q);
    if (activeStores.length > 0) params.set('retailers', activeStores.join(','));
    params.set('limit', '12');

    if (resultsContainer) {
      resultsContainer.style.opacity = '0.6';
    }

    try {
      const res = await fetch(`/api/retailers/search?${params.toString()}`);
      if (!res.ok) throw new Error('Search network error');
      const data = await res.json();
      renderMultiStoreResults(data.results, data.count);
    } catch (err) {
      console.error('Multi-store search error:', err);
      if (resultsContainer) {
        resultsContainer.innerHTML = `
          <div style="grid-column: 1 / -1; text-align: center; padding: 2rem; color: #ef4444;">
            <i class="fa-solid fa-triangle-exclamation" style="font-size: 2rem; margin-bottom: 0.5rem;"></i>
            <p>Could not fetch multi-store listings. Please check API connection status in Data Sources.</p>
          </div>
        `;
      }
    } finally {
      if (resultsContainer) {
        resultsContainer.style.opacity = '1';
      }
    }
  }

  function renderMultiStoreResults(items, count) {
    if (countBadge) {
      countBadge.textContent = `${count} Listings Found`;
    }

    if (!resultsContainer) return;

    if (!items || items.length === 0) {
      resultsContainer.innerHTML = `
        <div style="grid-column: 1 / -1; text-align: center; padding: 3rem; background: #f8fafc; border-radius: 12px; border: 1px dashed #cbd5e1;">
          <i class="fa-solid fa-store-slash" style="font-size: 2.5rem; color: #94a3b8; margin-bottom: 0.75rem;"></i>
          <h4 style="font-size: 1.1rem; color: #334155; margin-bottom: 0.25rem;">No cross-store products found</h4>
          <p style="color: #64748b; font-size: 0.85rem;">Try searching for "iPhone", "MacBook", "Sony", "Galaxy", or adjusting your store filters.</p>
        </div>
      `;
      return;
    }

    resultsContainer.innerHTML = items.map(item => {
      const discountPill = item.discount_percent > 0
        ? `<span class="badge" style="background: #16a34a; color: white; font-size: 0.7rem; padding: 2px 6px;">${item.discount_percent}% OFF</span>`
        : '';

      const isVerified = item.data_source === 'verified_api' || item.data_source === 'authorised_feed';
      const sourceBadge = isVerified
        ? `<span class="badge" style="background: rgba(16, 185, 129, 0.15); color: #10b981; font-size: 0.65rem; padding: 2px 6px; border: 1px solid rgba(16, 185, 129, 0.3);"><i class="fa-solid fa-circle-check"></i> Verified Store</span>`
        : `<span class="badge" style="background: rgba(100, 116, 139, 0.15); color: #64748b; font-size: 0.65rem; padding: 2px 6px; border: 1px solid rgba(100, 116, 139, 0.3);"><i class="fa-solid fa-flask"></i> Demo Sample</span>`;

      const storeColor = item.retailer_code === 'amazon_in' ? '#ff9900' :
                         item.retailer_code === 'flipkart' ? '#2874f0' :
                         item.retailer_code === 'croma' ? '#00b0b9' : '#e11d48';

      return `
        <div class="product-card" style="display: flex; flex-direction: column; justify-content: space-between; border-radius: 12px; overflow: hidden; background: #ffffff; border: 1px solid #e2e8f0; transition: transform 0.2s, box-shadow 0.2s;">
          <div style="position: relative; padding: 1rem; background: #f8fafc; display: flex; align-items: center; justify-content: center; height: 160px;">
            <div style="position: absolute; top: 8px; left: 8px; z-index: 2;">
              <span class="badge" style="background: ${storeColor}; color: #ffffff; font-size: 0.7rem; font-weight: 700; padding: 3px 7px; border-radius: 4px;">
                <i class="fa-solid fa-bag-shopping"></i> ${escapeHTML(item.retailer_name)}
              </span>
            </div>
            <div style="position: absolute; top: 8px; right: 8px; z-index: 2;">
              ${sourceBadge}
            </div>
            <a href="/products/${item.product_id}" style="display: flex; align-items: center; justify-content: center; width: 100%; height: 100%; text-decoration: none;">
              <img src="${escapeHTML(item.image_url || '/static/images/placeholder.svg')}" 
                   alt="${escapeHTML(item.title)}" 
                   loading="lazy"
                   onerror="window.handleImageError(this, '${escapeHTML(item.subcategory_slug || item.category_slug || '')}')"
                   style="max-height: 130px; max-width: 100%; object-fit: contain;">
            </a>
          </div>

          <div style="padding: 1rem; display: flex; flex-direction: column; flex: 1;">
            <div style="font-size: 0.75rem; font-weight: 700; color: #6366f1; text-transform: uppercase; margin-bottom: 0.25rem;">
              ${escapeHTML(item.brand || 'Catalog')}
            </div>
            <h4 style="font-size: 0.92rem; font-weight: 700; color: #1e293b; line-height: 1.35; margin-bottom: 0.6rem; min-height: 2.5rem;" title="${escapeHTML(item.title)}">
              <a href="/products/${item.product_id}" style="color: inherit; text-decoration: none;">
                ${escapeHTML(item.title.length > 55 ? item.title.substring(0, 55) + '...' : item.title)}
              </a>
            </h4>

            <div style="margin-top: auto;">
              <div style="display: flex; align-items: baseline; gap: 0.5rem; margin-bottom: 0.35rem;">
                <span style="font-size: 1.3rem; font-weight: 800; color: #059669;">
                  ${item.selling_price_formatted}
                </span>
                ${item.mrp && item.mrp > item.selling_price ? `<span style="font-size: 0.8rem; color: #94a3b8; text-decoration: line-through;">${item.mrp_formatted}</span>` : ''}
                ${discountPill}
              </div>

              <div style="display: flex; justify-content: space-between; align-items: center; font-size: 0.75rem; color: #64748b; margin-bottom: 0.75rem;">
                <span><i class="fa-solid fa-circle" style="font-size: 0.5rem; color: #10b981;"></i> ${item.stock_status === 'in_stock' ? 'In Stock' : item.stock_status}</span>
                <span>SKU: ${escapeHTML(item.retailer_sku || '')}</span>
              </div>

              <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.4rem;">
                <a href="/products/${item.product_id}" class="btn btn-secondary btn-sm" style="padding: 0.35rem 0.5rem; font-size: 0.8rem; text-align: center;">
                  <i class="fa-solid fa-chart-line"></i> Analytics
                </a>
                ${item.product_url && item.is_valid_url ? `
                <a href="${escapeHTML(item.product_url)}" target="_blank" rel="noopener noreferrer" class="btn btn-primary btn-sm" style="padding: 0.35rem 0.5rem; font-size: 0.8rem; text-align: center; background: ${storeColor}; border-color: ${storeColor};">
                  View Deal <i class="fa-solid fa-arrow-up-right-from-square"></i>
                </a>` : `
                <button type="button" class="btn btn-disabled btn-sm" disabled style="padding: 0.35rem 0.5rem; font-size: 0.75rem; text-align: center; background: #f1f5f9; color: #94a3b8; border: 1px solid #cbd5e1; cursor: not-allowed;" title="Product link unavailable">
                  <i class="fa-solid fa-link-slash"></i> Unavailable
                </button>`}
              </div>
            </div>
          </div>
        </div>
      `;
    }).join('');
  }

  function escapeHTML(str) {
    if (!str) return '';
    return str.replace(/[&<>'"]/g, 
      tag => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[tag] || tag)
    );
  }

  // Event Listeners
  if (searchInput) {
    searchInput.addEventListener('input', () => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(performMultiStoreSearch, 300);
    });
  }

  storeCheckboxes.forEach(cb => {
    cb.addEventListener('change', performMultiStoreSearch);
  });

  if (categorySelect) {
    categorySelect.addEventListener('change', (e) => {
      if (searchInput) {
        searchInput.value = e.target.value;
      }
      performMultiStoreSearch();
    });
  }

  // Initial load
  performMultiStoreSearch();
});