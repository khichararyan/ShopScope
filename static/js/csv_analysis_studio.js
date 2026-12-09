/**
 * ShopScope CSV Analysis Studio Controller
 * Handles Chart.js dynamic rendering, statistical analysis cards,
 * group-by aggregation, correlation heatmap, and automated insights.
 */

document.addEventListener('DOMContentLoaded', () => {
  let activeChartInstance = null;
  let datasetSchema = null;

  // Initialize studio
  initStudio();

  async function initStudio() {
    setupRestoreHandlers();
    mountInstantChart();
    loadDatasetSchema();
    setupTabSwitching();
    setupChartControls();
    setupStatsControls();
    loadKPIs();
    loadInsights();
    loadCorrelationMatrix();
    checkAndRestoreDataset();
  }

  /**
   * Mounts the pre-rendered initial chart from the DOM immediately
   */
  function mountInstantChart() {
    const canvas = document.getElementById('analyticsChartCanvas');
    if (!canvas) return false;

    const initialEl = document.getElementById('shopscopeInitialChart');
    if (initialEl) {
      try {
        const initialConfig = JSON.parse(initialEl.textContent);
        if (initialConfig && initialConfig.data && initialConfig.data.datasets && initialConfig.data.datasets.length > 0) {
          renderChart(canvas, initialConfig);
          return true;
        }
      } catch (e) {
        console.warn('Could not parse embedded initial chart:', e);
      }
    }
    return false;
  }

  /**
   * Loads dataset schema from embedded DOM JSON or falls back to fetch
   */
  function loadDatasetSchema() {
    const profileEl = document.getElementById('shopscopeDatasetProfile');
    if (profileEl) {
      try {
        const prof = JSON.parse(profileEl.textContent);
        if (prof && (prof.numerical_columns || prof.columns)) {
          datasetSchema = prof;
          populateColumnSelectors(prof);
          if (!activeChartInstance) {
            renderDefaultChart(prof);
          }
          return;
        }
      } catch (e) {
        console.warn('Could not parse embedded dataset profile:', e);
      }
    }
    fetchDatasetSchema();
  }

  function getSessionRestorePayload() {
    const rawContent = sessionStorage.getItem('shopscope_active_csv_content');
    const origName = sessionStorage.getItem('shopscope_active_csv_name') || 'dataset.csv';
    if (rawContent) {
      return { csv_content: rawContent, original_name: origName };
    }
    const rawBundle = sessionStorage.getItem('shopscope_stream_bundle');
    if (rawBundle) {
      try {
        return { stream_bundle: JSON.parse(rawBundle), original_name: origName };
      } catch (e) {}
    }
    return {};
  }

  function hasClientBackup() {
    return !!(sessionStorage.getItem('shopscope_active_csv_content') || sessionStorage.getItem('shopscope_stream_bundle'));
  }

  /**
   * Restores active CSV (or streaming bundle) from sessionStorage if serverless container was restarted
   */
  async function checkAndRestoreDataset() {
    const payload = getSessionRestorePayload();
    const origName = payload.original_name || 'dataset.csv';
    const banner = document.getElementById('restoreDatasetBanner');

    if ((payload.csv_content || payload.stream_bundle) && (window.ShopScopeNeedsRestore || banner)) {
      try {
        const res = await fetch('/csv-analytics/api/restore-csv', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (data.success) {
          if (banner) {
            banner.className = 'alert-box alert-success';
            banner.innerHTML = `<i class="fa-solid fa-circle-check"></i> Dataset <strong>${escapeHtml(origName)}</strong> synchronized successfully! Updating analysis...`;
          }
          window.location.reload();
          return true;
        }
      } catch (e) {
        console.warn('Dataset auto-restore notice:', e);
      }
    }
    return false;
  }

  async function restoreSessionOnServer() {
    const payload = getSessionRestorePayload();
    if (!payload.csv_content && !payload.stream_bundle) return false;
    try {
      const res = await fetch('/csv-analytics/api/restore-csv', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      return !!data.success;
    } catch (e) {
      return false;
    }
  }

  function setupRestoreHandlers() {
    const btnManualRestore = document.getElementById('btnManualRestore');
    if (btnManualRestore) {
      btnManualRestore.addEventListener('click', async () => {
        btnManualRestore.disabled = true;
        btnManualRestore.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Syncing...';
        const restored = await checkAndRestoreDataset();
        if (!restored) {
          window.location.reload();
        }
      });
    }
  }

  /**
   * Loads domain-specific KPI cards
   */
  function loadKPIs() {
    const kpiContainer = document.getElementById('kpiContainer');
    if (!kpiContainer) return;

    fetch('/csv-analytics/api/kpis')
      .then(res => res.json())
      .then(async data => {
        if (!data.success && hasClientBackup()) {
          await restoreSessionOnServer();
          const retryRes = await fetch('/csv-analytics/api/kpis');
          data = await retryRes.json();
        }
        if (data.success && data.kpis) {
          kpiContainer.innerHTML = data.kpis.map(kpi => `
            <div class="card" style="padding: 1.25rem; display: flex; align-items: flex-start; gap: 1rem; box-shadow: var(--shadow-sm);">
              <div style="width: 44px; height: 44px; border-radius: var(--radius-md); background: var(--primary-light); color: var(--primary); display: flex; align-items: center; justify-content: center; font-size: 1.2rem; flex-shrink: 0;">
                <i class="${kpi.icon || 'fa-solid fa-chart-line'}"></i>
              </div>
              <div style="flex: 1; min-width: 0;">
                <div style="font-size: 0.78rem; font-weight: 700; text-transform: uppercase; color: var(--text-muted); margin-bottom: 0.25rem;">
                  ${escapeHtml(kpi.label)}
                </div>
                <div style="font-size: 1.55rem; font-weight: 800; color: var(--text-main); line-height: 1.2; word-break: break-word;">
                  ${escapeHtml(kpi.value)}
                </div>
                <div style="font-size: 0.78rem; color: var(--text-muted); margin-top: 0.25rem;">
                  ${escapeHtml(kpi.subtext || '')}
                </div>
              </div>
            </div>
          `).join('');
        }
      })
      .catch(err => console.error('Failed loading KPIs:', err));
  }

  /**
   * Loads automated executive textual insights
   */
  function loadInsights() {
    const insightsContainer = document.getElementById('insightsContainer');
    if (!insightsContainer) return;

    fetch('/csv-analytics/api/insights')
      .then(res => res.json())
      .then(async data => {
        if (!data.success && hasClientBackup()) {
          await restoreSessionOnServer();
          const retryRes = await fetch('/csv-analytics/api/insights');
          data = await retryRes.json();
        }
        if (data.success && data.insights) {
          insightsContainer.innerHTML = data.insights.map(item => {
            let badgeClass = 'badge-primary';
            if (item.badge === 'success') badgeClass = 'col-badge-num';
            if (item.badge === 'warning') badgeClass = 'col-badge-cat';
            if (item.badge === 'danger') badgeClass = 'alert-error';
            if (item.badge === 'info') badgeClass = 'col-badge-date';

            return `
              <div style="background: var(--bg-body); border-left: 4px solid var(--primary); border-radius: var(--radius-sm); padding: 1rem 1.25rem; margin-bottom: 0.85rem;">
                <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.35rem; flex-wrap: wrap; gap: 0.5rem;">
                  <div style="font-weight: 700; font-size: 0.95rem; color: var(--text-main); display: flex; align-items: center; gap: 0.5rem;">
                    <i class="${item.icon}" style="color: var(--primary);"></i>
                    <span>${escapeHtml(item.title)}</span>
                  </div>
                  <span class="badge ${badgeClass}" style="font-size: 0.75rem;">${escapeHtml(item.type)}</span>
                </div>
                <p style="font-size: 0.88rem; color: var(--text-muted); line-height: 1.5; margin: 0;">
                  ${item.text}
                </p>
              </div>
            `;
          }).join('');
        }
      })
      .catch(err => console.error('Failed loading insights:', err));
  }

  /**
   * Fetches dataset schema columns for dropdowns
   */
  function fetchDatasetSchema() {
    fetch('/csv-analytics/session-dataset')
      .then(res => res.json())
      .then(async data => {
        if (!data.success && hasClientBackup()) {
          await restoreSessionOnServer();
          const retryRes = await fetch('/csv-analytics/session-dataset');
          data = await retryRes.json();
        }
        if (data.success && data.profile) {
          datasetSchema = data.profile;
          populateColumnSelectors(data.profile);
          if (!activeChartInstance) {
            renderDefaultChart(data.profile);
          }
        }
      })
      .catch(err => console.error('Failed fetching dataset schema:', err));
  }

  /**
   * Populates all column dropdowns with robust fallbacks
   */
  function populateColumnSelectors(profile) {
    const chartGroupBy = document.getElementById('chartGroupBy');
    const chartMetric = document.getElementById('chartMetric');
    const chartSecondary = document.getElementById('chartSecondary');
    const statColumnSelect = document.getElementById('statColumnSelect');
    const aggGroupSelect = document.getElementById('aggGroupSelect');
    const aggValueSelect = document.getElementById('aggValueSelect');

    const allCols = (profile.columns || []).map(c => typeof c === 'string' ? c : c.name);
    const catCols = [...(profile.categorical_columns || []), ...(profile.datetime_columns || [])];
    const finalCatCols = catCols.length > 0 ? catCols : allCols;

    const numCols = (profile.numerical_columns || []);
    const finalNumCols = numCols.length > 0 ? numCols : allCols;

    // Chart Group By
    if (chartGroupBy && chartGroupBy.options.length === 0) {
      chartGroupBy.innerHTML = finalCatCols.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
    }

    // Chart Metric
    if (chartMetric && chartMetric.options.length === 0) {
      chartMetric.innerHTML = finalNumCols.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
    }

    // Secondary Metric (Scatter)
    if (chartSecondary && chartSecondary.options.length === 0) {
      chartSecondary.innerHTML = finalNumCols.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
      if (finalNumCols.length > 1) chartSecondary.selectedIndex = 1;
    }

    // Stats Column Select
    if (statColumnSelect && statColumnSelect.options.length <= 1) {
      statColumnSelect.innerHTML = `<option value="">-- All Numerical Columns --</option>` +
        finalNumCols.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
    }

    // Aggregator Selectors
    if (aggGroupSelect && aggGroupSelect.options.length === 0) {
      aggGroupSelect.innerHTML = finalCatCols.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
    }
    if (aggValueSelect && aggValueSelect.options.length === 0) {
      aggValueSelect.innerHTML = finalNumCols.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
    }
  }

  /**
   * Renders default smart chart
   */
  function renderDefaultChart(profile) {
    if (activeChartInstance) return;
    const chartGroupBy = document.getElementById('chartGroupBy');
    const chartMetric = document.getElementById('chartMetric');
    const groupCol = (chartGroupBy && chartGroupBy.value) || (profile.categorical_columns && profile.categorical_columns[0]) || (profile.columns && profile.columns[0]);
    const metricCol = (chartMetric && chartMetric.value) || (profile.numerical_columns && profile.numerical_columns[0]) || (profile.columns && profile.columns[1]);
    if (groupCol && metricCol) {
      requestChartData('bar', groupCol, metricCol, 'sum');
    }
  }

  /**
   * Setup Chart controls
   */
  function setupChartControls() {
    const chartType = document.getElementById('chartType');
    const chartGroupBy = document.getElementById('chartGroupBy');
    const chartMetric = document.getElementById('chartMetric');
    const chartAgg = document.getElementById('chartAgg');
    const chartSecondaryWrap = document.getElementById('chartSecondaryWrap');
    const chartSecondary = document.getElementById('chartSecondary');
    const btnUpdateChart = document.getElementById('btnUpdateChart');
    const btnDownloadChart = document.getElementById('btnDownloadChart');

    if (chartType) {
      chartType.addEventListener('change', () => {
        if (chartType.value === 'scatter') {
          if (chartSecondaryWrap) chartSecondaryWrap.style.display = 'block';
        } else {
          if (chartSecondaryWrap) chartSecondaryWrap.style.display = 'none';
        }
      });
    }

    if (btnUpdateChart) {
      btnUpdateChart.addEventListener('click', () => {
        const type = chartType.value;
        const group = chartGroupBy.value;
        const metric = chartMetric.value;
        const agg = chartAgg.value;
        const secondary = chartSecondary ? chartSecondary.value : null;

        requestChartData(type, group, metric, agg, secondary);
      });
    }

    if (btnDownloadChart) {
      btnDownloadChart.addEventListener('click', () => {
        if (!activeChartInstance) return;
        const imgUrl = activeChartInstance.toBase64Image();
        const a = document.createElement('a');
        a.href = imgUrl;
        a.download = `ShopScope_Chart_${Date.now()}.png`;
        a.click();
      });
    }
  }

  /**
   * Fetches chart data from server and renders Chart.js
   */
  function requestChartData(chartType, groupBy, metric, aggFunc, secondaryMetric) {
    const canvas = document.getElementById('analyticsChartCanvas');
    if (!canvas) return;

    fetch('/csv-analytics/api/chart-data', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        chart_type: chartType,
        group_by: groupBy,
        metric: metric,
        agg_func: aggFunc,
        secondary_metric: secondaryMetric,
        ...getSessionRestorePayload()
      })
    })
      .then(res => res.json())
      .then(resData => {
        if (resData.success && resData.chart) {
          renderChart(canvas, resData.chart);
        } else {
          console.warn('Failed to generate chart:', resData.error);
        }
      })
      .catch(err => {
        console.error('Chart error:', err);
      });
  }

  /**
   * Mounts Chart.js instance with professional design
   */
  function renderChart(canvas, chartConfig) {
    if (activeChartInstance) {
      activeChartInstance.destroy();
    }

    const ctx = canvas.getContext('2d');
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    const gridColor = isDark ? 'rgba(255, 255, 255, 0.08)' : 'rgba(0, 0, 0, 0.06)';
    const textColor = isDark ? '#94a3b8' : '#64748b';

    const mergedOptions = {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          display: chartConfig.type === 'doughnut' || chartConfig.type === 'pie',
          position: 'right',
          labels: { color: textColor, font: { family: 'inherit', size: 12 } }
        },
        tooltip: {
          backgroundColor: isDark ? '#1e293b' : '#0f172a',
          titleColor: '#ffffff',
          bodyColor: '#e2e8f0',
          padding: 10,
          cornerRadius: 6
        }
      },
      scales: chartConfig.type === 'doughnut' || chartConfig.type === 'pie' ? {} : {
        x: {
          grid: { color: gridColor },
          ticks: { color: textColor, maxRotation: 45, autoSkip: true }
        },
        y: {
          grid: { color: gridColor },
          ticks: { color: textColor }
        }
      }
    };

    activeChartInstance = new Chart(ctx, {
      type: chartConfig.type,
      data: chartConfig.data,
      options: mergedOptions
    });
  }

  /**
   * Setup Statistics Controls
   */
  function setupStatsControls() {
    const statSelect = document.getElementById('statColumnSelect');
    if (statSelect) {
      statSelect.addEventListener('change', () => {
        loadDefaultStatistics(datasetSchema, statSelect.value);
      });
    }
  }

  /**
   * Loads and displays statistical metrics
   */
  function loadDefaultStatistics(profile, specificCol = '') {
    const container = document.getElementById('statisticsDisplayArea');
    if (!container) return;

    container.innerHTML = '<div style="text-align:center; padding: 2.5rem; color: var(--text-muted);"><i class="fa-solid fa-spinner fa-spin"></i> Calculating statistics...</div>';

    fetch('/csv-analytics/api/stats', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        column: specificCol,
        ...getSessionRestorePayload()
      })
    })
      .then(res => res.json())
      .then(data => {
        if (data.success) {
          if (data.stats) {
            container.innerHTML = renderSingleStatCard(data.stats);
          } else if (data.stats_list && data.stats_list.length > 0) {
            const totalCards = data.stats_list.length;
            const visibleCards = totalCards > 30 ? data.stats_list.slice(0, 30) : data.stats_list;
            const noteBanner = totalCards > 30
              ? `<div class="alert-box alert-info" style="margin-bottom: 1rem;"><i class="fa-solid fa-layer-group"></i> Showing detailed outlier breakdown cards for top <strong>30</strong> of <strong>${totalCards}</strong> numeric attributes. Use the dropdown above to inspect any specific column individually.</div>`
              : '';
            container.innerHTML = noteBanner + visibleCards.map(s => renderSingleStatCard(s)).join('');
          } else {
            container.innerHTML = '<div style="text-align:center; padding: 2.5rem; color: var(--text-muted);"><i class="fa-solid fa-circle-info"></i> No numerical statistics found for this selection.</div>';
          }
        } else {
          container.innerHTML = `<div style="text-align:center; padding: 2.5rem; color: var(--danger);"><i class="fa-solid fa-triangle-exclamation"></i> ${escapeHtml(data.error || 'Failed to load statistics')}</div>`;
        }
      })
      .catch(err => {
        console.error('Failed loading stats:', err);
        container.innerHTML = '<div style="text-align:center; padding: 2.5rem; color: var(--danger);"><i class="fa-solid fa-triangle-exclamation"></i> Network error loading statistics.</div>';
      });
  }

  function renderSingleStatCard(stats) {
    return `
      <div class="card" style="margin-bottom: 1.5rem;">
        <div style="display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid var(--border); padding-bottom: 0.75rem; margin-bottom: 1rem; flex-wrap: wrap; gap: 0.5rem;">
          <div>
            <h3 style="font-size: 1.2rem; font-weight: 700; color: var(--text-main);">
              <i class="fa-solid fa-calculator" style="color: var(--primary);"></i> ${escapeHtml(stats.column)}
            </h3>
            <span style="font-size: 0.8rem; color: var(--text-muted);">${stats.count.toLocaleString()} valid observations &bull; Distribution: <strong>${stats.skew_description}</strong> (Skew: ${stats.skewness})</span>
          </div>
          <div>
            ${stats.outlier_count > 0 
              ? `<span class="col-badge col-badge-cat"><i class="fa-solid fa-triangle-exclamation"></i> ${stats.outlier_count} Outliers (${stats.outlier_percentage}%)</span>` 
              : `<span class="col-badge col-badge-num"><i class="fa-solid fa-check"></i> No Outliers</span>`}
          </div>
        </div>

        <!-- 8-card grid -->
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 0.85rem; margin-bottom: 1rem;">
          <div style="background: var(--bg-body); padding: 0.75rem; border-radius: var(--radius-sm); border: 1px solid var(--border);">
            <div style="font-size: 0.72rem; color: var(--text-muted); text-transform: uppercase;">Mean (Avg)</div>
            <div style="font-size: 1.2rem; font-weight: 700; color: var(--text-main);">${stats.mean.toLocaleString()}</div>
          </div>
          <div style="background: var(--bg-body); padding: 0.75rem; border-radius: var(--radius-sm); border: 1px solid var(--border);">
            <div style="font-size: 0.72rem; color: var(--text-muted); text-transform: uppercase;">Median (Q2)</div>
            <div style="font-size: 1.2rem; font-weight: 700; color: var(--text-main);">${stats.median.toLocaleString()}</div>
          </div>
          <div style="background: var(--bg-body); padding: 0.75rem; border-radius: var(--radius-sm); border: 1px solid var(--border);">
            <div style="font-size: 0.72rem; color: var(--text-muted); text-transform: uppercase;">Std Deviation</div>
            <div style="font-size: 1.2rem; font-weight: 700; color: var(--text-main);">${stats.std_dev.toLocaleString()}</div>
          </div>
          <div style="background: var(--bg-body); padding: 0.75rem; border-radius: var(--radius-sm); border: 1px solid var(--border);">
            <div style="font-size: 0.72rem; color: var(--text-muted); text-transform: uppercase;">Min</div>
            <div style="font-size: 1.2rem; font-weight: 700; color: var(--text-main);">${stats.min.toLocaleString()}</div>
          </div>
          <div style="background: var(--bg-body); padding: 0.75rem; border-radius: var(--radius-sm); border: 1px solid var(--border);">
            <div style="font-size: 0.72rem; color: var(--text-muted); text-transform: uppercase;">Max</div>
            <div style="font-size: 1.2rem; font-weight: 700; color: var(--text-main);">${stats.max.toLocaleString()}</div>
          </div>
          <div style="background: var(--bg-body); padding: 0.75rem; border-radius: var(--radius-sm); border: 1px solid var(--border);">
            <div style="font-size: 0.72rem; color: var(--text-muted); text-transform: uppercase;">Q1 (25th %)</div>
            <div style="font-size: 1.2rem; font-weight: 700; color: var(--text-main);">${stats.q1.toLocaleString()}</div>
          </div>
          <div style="background: var(--bg-body); padding: 0.75rem; border-radius: var(--radius-sm); border: 1px solid var(--border);">
            <div style="font-size: 0.72rem; color: var(--text-muted); text-transform: uppercase;">Q3 (75th %)</div>
            <div style="font-size: 1.2rem; font-weight: 700; color: var(--text-main);">${stats.q3.toLocaleString()}</div>
          </div>
          <div style="background: var(--bg-body); padding: 0.75rem; border-radius: var(--radius-sm); border: 1px solid var(--border);">
            <div style="font-size: 0.72rem; color: var(--text-muted); text-transform: uppercase;">IQR Range</div>
            <div style="font-size: 1.2rem; font-weight: 700; color: var(--text-main);">${stats.iqr.toLocaleString()}</div>
          </div>
        </div>

        ${stats.outlier_count > 0 ? `
          <div style="background: rgba(245, 158, 11, 0.08); border: 1px solid rgba(245, 158, 11, 0.3); border-radius: var(--radius-sm); padding: 0.75rem 1rem; font-size: 0.85rem;">
            <strong>IQR Outlier Thresholds:</strong> Lower Limit = ${stats.lower_bound.toLocaleString()} &bull; Upper Limit = ${stats.upper_bound.toLocaleString()}<br>
            <span style="color: var(--text-muted);">Sample Outlier Values: ${stats.outlier_values.join(', ')}</span>
          </div>
        ` : ''}
      </div>
    `;
  }

  function renderCorrelationMatrixData(corrContainer, cData) {
    if (!cData || !cData.columns || cData.columns.length < 2) {
      corrContainer.innerHTML = `<div style="text-align: center; color: var(--text-muted); padding: 2rem;">Requires at least two numerical attributes for correlation matrix.</div>`;
      return;
    }

    const columns = cData.columns;
    const matrix = cData.matrix || [];
    const topCorrelations = cData.top_correlations || [];
    const totalNumCols = cData.total_numeric_columns || columns.length;

    const scopeNotice = totalNumCols > columns.length
      ? `<div class="alert-box alert-info" style="margin-bottom: 1rem;"><i class="fa-solid fa-circle-nodes"></i> Analyzed all <strong>${totalNumCols}</strong> numerical attributes. Displaying the correlation heatmap for the top <strong>${columns.length}</strong> strongest-correlated focal columns, plus global pair rankings below.</div>`
      : '';

    let tableHtml = `
      ${scopeNotice}
      <div class="data-preview-table-container" style="margin-bottom: 1.5rem;">
        <table class="data-preview-table">
          <thead>
            <tr>
              <th>Attribute</th>
              ${columns.map(c => `<th>${escapeHtml(c)}</th>`).join('')}
            </tr>
          </thead>
          <tbody>
            ${columns.map((c, i) => `
              <tr>
                <td style="font-weight: 700; background: var(--bg-body);">${escapeHtml(c)}</td>
                ${(matrix[i] || []).map(val => {
                  const numVal = Number(val) || 0;
                  let bg = 'transparent';
                  if (numVal > 0.5 && numVal < 0.9999) bg = 'rgba(16, 185, 129, 0.22)';
                  else if (numVal > 0.25 && numVal < 0.9999) bg = 'rgba(79, 70, 229, 0.14)';
                  else if (numVal < -0.5) bg = 'rgba(239, 68, 68, 0.22)';
                  else if (numVal < -0.25) bg = 'rgba(239, 68, 68, 0.12)';
                  return `<td style="background: ${bg}; font-weight: ${Math.abs(numVal - 1) < 1e-4 ? '700' : 'normal'}; text-align: center;">${numVal.toFixed(2)}</td>`;
                }).join('')}
              </tr>
            `).join('')}
          </tbody>
        </table>
      </div>
    `;

    let pairsHtml = '';
    if (topCorrelations.length > 0) {
      pairsHtml = `
        <h4 style="font-size: 1rem; font-weight: 700; margin-bottom: 0.75rem; color: var(--text-main);">
          <i class="fa-solid fa-ranking-star"></i> Strongest Numerical Relationships
        </h4>
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 0.85rem;">
          ${topCorrelations.map(p => {
            const relLabel = p.relationship || ([p.strength, p.direction].filter(Boolean).join(' ') + ' Correlation');
            return `
              <div style="background: var(--bg-body); border: 1px solid var(--border); border-radius: var(--radius-sm); padding: 0.85rem 1rem; display: flex; align-items: center; justify-content: space-between;">
                <div>
                  <div style="font-weight: 700; font-size: 0.88rem; color: var(--text-main);">${escapeHtml(p.col1)} &bull; ${escapeHtml(p.col2)}</div>
                  <div style="font-size: 0.78rem; color: var(--text-muted);">${escapeHtml(relLabel)}</div>
                </div>
                <span class="badge ${p.correlation >= 0 ? 'col-badge-num' : 'col-badge-cat'}" style="font-size: 0.9rem; font-weight: 700;">
                  r = ${Number(p.correlation).toFixed(3)}
                </span>
              </div>
            `;
          }).join('')}
        </div>
      `;
    }

    corrContainer.innerHTML = tableHtml + pairsHtml;
  }

  /**
   * Loads Correlation Matrix
   */
  function loadCorrelationMatrix() {
    const corrContainer = document.getElementById('correlationContainer');
    if (!corrContainer) return;

    const initialCorrEl = document.getElementById('shopscopeInitialCorrelations');
    if (initialCorrEl) {
      try {
        const embedded = JSON.parse(initialCorrEl.textContent);
        if (embedded && embedded.columns && embedded.columns.length >= 2) {
          renderCorrelationMatrixData(corrContainer, embedded);
          return;
        }
      } catch (e) {
        console.warn('Could not parse embedded correlations:', e);
      }
    }

    fetch('/csv-analytics/api/correlations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(getSessionRestorePayload())
    })
      .then(res => res.json())
      .then(async data => {
        if (!data.success && hasClientBackup()) {
          await restoreSessionOnServer();
          const retryRes = await fetch('/csv-analytics/api/correlations', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(getSessionRestorePayload())
          });
          data = await retryRes.json();
        }
        if (data.success && data.data && data.data.columns && data.data.columns.length >= 2) {
          renderCorrelationMatrixData(corrContainer, data.data);
        } else {
          corrContainer.innerHTML = `<div style="text-align: center; color: var(--text-muted); padding: 2rem;">${escapeHtml((data && data.error) || 'Requires at least two numerical attributes for correlation matrix.')}</div>`;
        }
      })
      .catch(err => {
        console.error('Correlation error:', err);
        corrContainer.innerHTML = `<div style="text-align: center; color: var(--danger); padding: 2rem;"><i class="fa-solid fa-triangle-exclamation"></i> Failed to compute correlation matrix. Please refresh or re-upload the CSV dataset.</div>`;
      });
  }

  /**
   * Tab Switching
   */
  function setupTabSwitching() {
    const tabBtns = document.querySelectorAll('.studio-tab-btn');
    const tabPanes = document.querySelectorAll('.studio-tab-pane');

    tabBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        const targetId = btn.getAttribute('data-tab');

        tabBtns.forEach(b => b.classList.remove('active'));
        tabPanes.forEach(p => p.style.display = 'none');

        btn.classList.add('active');
        const targetPane = document.getElementById(targetId);
        if (targetPane) targetPane.style.display = 'block';

        // Redraw chart if switching to chart tab
        if (targetId === 'tabVisualizer' && activeChartInstance) {
          activeChartInstance.resize();
        }
      });
    });
  }

  function escapeHtml(str) {
    if (!str) return '';
    return String(str).replace(/[&<>'"]/g, 
      tag => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        "'": '&#39;',
        '"': '&quot;'
      }[tag] || tag)
    );
  }
});
