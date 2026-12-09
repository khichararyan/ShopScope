/**
 * ShopScope Smart CSV Analytics Frontend Controller
 * Handles drag-and-drop file upload, sample dataset loading,
 * dynamic profile rendering, and data preview tables.
 */

document.addEventListener('DOMContentLoaded', () => {
  const dropzoneCard = document.getElementById('dropzoneCard');
  const csvFileInput = document.getElementById('csvFileInput');
  const uploadStatus = document.getElementById('uploadStatus');
  const datasetProfileArea = document.getElementById('datasetProfileArea');
  const clearDatasetBtn = document.getElementById('clearDatasetBtn');

  // Auto-load session dataset if already loaded
  checkExistingSessionDataset();

  if (dropzoneCard && csvFileInput) {
    // Click on dropzone opens file dialog
    dropzoneCard.addEventListener('click', (e) => {
      if (e.target.tagName !== 'BUTTON' && e.target.tagName !== 'A' && e.target.id !== 'csvFileInput') {
        csvFileInput.click();
      }
    });

    // Drag & Drop handlers
    ['dragenter', 'dragover'].forEach(eventName => {
      dropzoneCard.addEventListener(eventName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropzoneCard.classList.add('drag-over');
      }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
      dropzoneCard.addEventListener(eventName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropzoneCard.classList.remove('drag-over');
      }, false);
    });

    dropzoneCard.addEventListener('drop', (e) => {
      const dt = e.dataTransfer;
      const files = dt.files;
      if (files.length > 0) {
        handleFileUpload(files[0]);
      }
    });

    csvFileInput.addEventListener('change', () => {
      if (csvFileInput.files.length > 0) {
        handleFileUpload(csvFileInput.files[0]);
      }
    });
  }

  // Sample dataset load buttons
  document.querySelectorAll('.btn-load-sample').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      const sampleName = btn.getAttribute('data-sample');
      loadSampleDataset(sampleName, btn);
    });
  });

  // Clear dataset button
  if (clearDatasetBtn) {
    clearDatasetBtn.addEventListener('click', clearActiveDataset);
  }

  async function safeParseJsonResponse(res) {
    const rawText = await res.text();
    try {
      return JSON.parse(rawText);
    } catch (e) {
      return {
        success: false,
        error: `Server returned HTTP ${res.status}${res.statusText ? ' (' + res.statusText + ')' : ''}`
      };
    }
  }

  /**
   * Uploads user CSV file (standard upload for <=3.5 MB, chunked / streaming engine for large CSVs)
   */
  async function handleFileUpload(file) {
    if (!file.name.toLowerCase().endsWith('.csv')) {
      showStatus('Invalid file format. Please upload a .csv file.', 'danger');
      return;
    }

    if (file.size === 0) {
      showStatus('The selected CSV file is empty (0 bytes).', 'danger');
      return;
    }

    const SERVERLESS_SAFE_LIMIT = 3.5 * 1024 * 1024; // 3.5 MB stays safely under Vercel 4.5 MB limit

    if (file.size <= SERVERLESS_SAFE_LIMIT) {
      try {
        sessionStorage.removeItem('shopscope_stream_bundle');
      } catch (e) {}

      // Cache small CSV content in browser sessionStorage for resilience across serverless containers
      const reader = new FileReader();
      reader.onload = function(evt) {
        try {
          sessionStorage.setItem('shopscope_active_csv_content', evt.target.result);
          sessionStorage.setItem('shopscope_active_csv_name', file.name);
        } catch (e) {
          console.warn('Could not cache CSV in sessionStorage:', e);
        }
      };
      reader.readAsText(file);

      const formData = new FormData();
      formData.append('file', file);

      showStatus(`Uploading and profiling <strong>${escapeHtml(file.name)}</strong>...`, 'info', true);

      try {
        const res = await fetch('/csv-analytics/upload', {
          method: 'POST',
          body: formData
        });
        const data = await safeParseJsonResponse(res);
        if (res.ok && data.success) {
          showStatus(`Successfully loaded and analyzed <strong>${escapeHtml(data.original_name)}</strong>!`, 'success');
          renderDatasetProfile(data.profile);
        } else {
          showStatus(`Error: ${escapeHtml(data.error || 'Failed to process CSV')}`, 'danger');
        }
      } catch (err) {
        console.error('Upload error:', err);
        // Fallback to browser streaming engine if upload connection dropped
        if (window.CSVStreamAnalyzer) {
          await runBrowserStreamingUpload(file);
        } else {
          showStatus('Network error while uploading CSV dataset. Please check your connection and try again.', 'danger');
        }
      }
      return;
    }

    // Large CSV (> 3.5 MB, including 10+ lakh rows & 100+ columns)
    try {
      sessionStorage.removeItem('shopscope_active_csv_content');
      sessionStorage.setItem('shopscope_active_csv_name', file.name);
    } catch (e) {}

    if (window.ShopScopeServerless) {
      await runBrowserStreamingUpload(file);
      return;
    }

    await runChunkedServerUpload(file);
  }

  async function runChunkedServerUpload(file) {
    const CHUNK_SIZE = 2 * 1024 * 1024; // 2 MB binary chunks
    const totalChunks = Math.ceil(file.size / CHUNK_SIZE);
    const uploadId = 'up_' + Date.now().toString(36) + '_' + Math.random().toString(36).slice(2, 8);
    const sizeMb = (file.size / (1024 * 1024)).toFixed(1);

    try {
      for (let i = 0; i < totalChunks; i++) {
        const start = i * CHUNK_SIZE;
        const end = Math.min(start + CHUNK_SIZE, file.size);
        const blob = file.slice(start, end);

        const fd = new FormData();
        fd.append('upload_id', uploadId);
        fd.append('chunk_index', String(i));
        fd.append('total_chunks', String(totalChunks));
        fd.append('chunk', blob, `${file.name}.part${i}`);

        const pct = Math.min(82, Math.round(((i + 1) / totalChunks) * 80));
        showStatus(`Uploading <strong>${escapeHtml(file.name)}</strong> (${sizeMb} MB) &mdash; chunk ${i + 1}/${totalChunks}...`, 'info', true, pct);

        const res = await fetch('/csv-analytics/api/upload-chunk', {
          method: 'POST',
          body: fd
        });
        const data = await safeParseJsonResponse(res);

        if (res.status === 409 || res.status === 413 || data.code === 'container_miss') {
          console.warn('Chunk upload hit stateless boundary; switching to streaming analyzer fallback.');
          await runBrowserStreamingUpload(file);
          return;
        }

        if (!res.ok || !data.success) {
          showStatus(`Error uploading chunk ${i + 1}: ${escapeHtml(data.error || 'Upload rejected')}`, 'danger');
          return;
        }
      }

      showStatus(`Processing all rows &amp; 100+ column engine for <strong>${escapeHtml(file.name)}</strong>...`, 'info', true, 90);

      const compRes = await fetch('/csv-analytics/api/upload-complete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          upload_id: uploadId,
          filename: file.name,
          total_chunks: totalChunks
        })
      });
      const compData = await safeParseJsonResponse(compRes);

      if (compRes.status === 409 || compData.code === 'container_miss') {
        await runBrowserStreamingUpload(file);
        return;
      }

      if (compRes.ok && compData.success) {
        showStatus(`Successfully streamed and analyzed <strong>${escapeHtml(compData.original_name)}</strong> (${(compData.profile.total_rows || 0).toLocaleString()} rows)!`, 'success');
        renderDatasetProfile(compData.profile);
      } else {
        showStatus(`Error: ${escapeHtml(compData.error || 'Failed to finalize CSV dataset')}`, 'danger');
      }
    } catch (err) {
      console.warn('Chunked upload interrupted, trying streaming fallback:', err);
      if (window.CSVStreamAnalyzer) {
        await runBrowserStreamingUpload(file);
      } else {
        showStatus('Network error while uploading large CSV dataset.', 'danger');
      }
    }
  }

  async function runBrowserStreamingUpload(file) {
    if (!window.CSVStreamAnalyzer) {
      showStatus('Streaming CSV module failed to load. Please refresh the page.', 'danger');
      return;
    }

    const sizeMb = (file.size / (1024 * 1024)).toFixed(1);
    showStatus(`Streaming <strong>${escapeHtml(file.name)}</strong> (${sizeMb} MB) cleanly in browser chunks...`, 'info', true, 2);

    try {
      const bundle = await window.CSVStreamAnalyzer.analyzeFile(file, (pct, msg) => {
        showStatus(`Analyzing <strong>${escapeHtml(file.name)}</strong> (${sizeMb} MB): ${escapeHtml(msg)}`, 'info', true, pct);
      });

      showStatus(`Syncing analytics profile for <strong>${escapeHtml(file.name)}</strong>...`, 'info', true, 96);

      // Persist compact stream bundle in sessionStorage when possible for serverless resilience
      try {
        const serialized = JSON.stringify(bundle);
        if (serialized.length < 3.2 * 1024 * 1024) {
          sessionStorage.setItem('shopscope_stream_bundle', serialized);
        } else {
          const compact = { ...bundle, sample_csv: '' };
          sessionStorage.setItem('shopscope_stream_bundle', JSON.stringify(compact));
        }
      } catch (e) {
        console.warn('Could not cache stream bundle in sessionStorage:', e);
      }

      const res = await fetch('/csv-analytics/api/ingest-stream-summary', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(bundle)
      });
      const data = await safeParseJsonResponse(res);

      if (res.ok && data.success) {
        showStatus(`Successfully analyzed <strong>${escapeHtml(data.original_name)}</strong> (${(data.profile.total_rows || 0).toLocaleString()} rows &times; ${data.profile.total_columns} cols)!`, 'success');
        renderDatasetProfile(data.profile);
      } else {
        showStatus(`Error: ${escapeHtml(data.error || 'Failed to store streaming analysis')}`, 'danger');
      }
    } catch (err) {
      console.error('Streaming analysis error:', err);
      showStatus(`Could not analyze dataset: ${escapeHtml(err.message || 'Unknown error')}`, 'danger');
    }
  }

  /**
   * Loads a pre-built sample dataset
   */
  function loadSampleDataset(sampleName, btn) {
    // Clear custom uploaded CSV cache so sample takes active precedence
    try {
      sessionStorage.removeItem('shopscope_active_csv_content');
      sessionStorage.removeItem('shopscope_active_csv_name');
      sessionStorage.removeItem('shopscope_stream_bundle');
    } catch (e) {}

    const originalText = btn.innerHTML;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Loading...';
    btn.disabled = true;

    showStatus(`Loading sample dataset <strong>${escapeHtml(sampleName)}</strong>...`, 'info', true);

    fetch('/csv-analytics/sample-load', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ sample_name: sampleName })
    })
      .then(res => res.json())
      .then(data => {
        btn.innerHTML = originalText;
        btn.disabled = false;
        if (data.success) {
          showStatus(`Sample dataset <strong>${escapeHtml(data.original_name)}</strong> loaded successfully!`, 'success');
          renderDatasetProfile(data.profile);
        } else {
          showStatus(`Error: ${data.error || 'Failed to load sample'}`, 'danger');
        }
      })
      .catch(err => {
        btn.innerHTML = originalText;
        btn.disabled = false;
        console.error('Sample load error:', err);
        showStatus('Network error while loading sample dataset.', 'danger');
      });
  }

  /**
   * Checks if an active dataset already exists in the session
   */
  function checkExistingSessionDataset() {
    fetch('/csv-analytics/session-dataset')
      .then(res => res.json())
      .then(data => {
        if (data.success && data.profile) {
          renderDatasetProfile(data.profile);
        }
      })
      .catch(() => {
        // No active dataset, silent ignore
      });
  }

  /**
   * Clears active session dataset
   */
  function clearActiveDataset() {
    try {
      sessionStorage.removeItem('shopscope_active_csv_content');
      sessionStorage.removeItem('shopscope_active_csv_name');
      sessionStorage.removeItem('shopscope_stream_bundle');
    } catch (e) {}

    fetch('/csv-analytics/clear-session', { method: 'POST' })
      .then(res => res.json())
      .then(data => {
        if (datasetProfileArea) {
          datasetProfileArea.style.display = 'none';
        }
        showStatus('Active dataset cleared. You can upload a new dataset.', 'info');
      });
  }

  /**
   * Shows status message (with optional progress bar for multi-MB streaming uploads)
   */
  function showStatus(message, type, loading = false, progressPct = null) {
    if (!uploadStatus) return;
    uploadStatus.style.display = 'block';

    let alertClass = 'alert-info';
    let icon = 'fa-info-circle';
    if (type === 'success') { alertClass = 'alert-success'; icon = 'fa-circle-check'; }
    if (type === 'danger') { alertClass = 'alert-error'; icon = 'fa-triangle-exclamation'; }

    const barHtml = (progressPct !== null && loading) ? `
      <div style="margin-top: 0.65rem; background: rgba(15, 23, 42, 0.08); border-radius: 999px; height: 8px; overflow: hidden;">
        <div style="width: ${Math.max(2, Math.min(100, progressPct))}%; height: 100%; background: var(--primary); transition: width 0.2s ease;"></div>
      </div>
    ` : '';

    uploadStatus.innerHTML = `
      <div class="alert-box ${alertClass}" style="margin-top: 1.25rem; text-align: left;">
        <div style="display: flex; align-items: center; gap: 0.75rem;">
          <i class="fa-solid ${loading ? 'fa-spinner fa-spin' : icon}"></i>
          <span style="flex: 1;">${message}</span>
          ${progressPct !== null && loading ? `<strong style="font-size: 0.85rem;">${progressPct}%</strong>` : ''}
        </div>
        ${barHtml}
      </div>
    `;
  }

  /**
   * Renders the complete profiling card and data preview
   */
  function renderDatasetProfile(profile) {
    if (!datasetProfileArea) return;
    datasetProfileArea.style.display = 'block';

    // Scroll smoothly to results
    datasetProfileArea.scrollIntoView({ behavior: 'smooth', block: 'start' });

    const healthScore = profile.health_score !== undefined ? profile.health_score : 100;
    const colCounts = profile.column_counts || {
      numerical: (profile.numerical_columns || []).length,
      categorical: (profile.categorical_columns || []).length,
      datetime: (profile.datetime_columns || []).length,
      identifier: (profile.identifier_columns || []).length
    };
    const domainObj = profile.domain || {
      domain: 'General Tabular Dataset',
      icon: 'fa-solid fa-table',
      confidence: 75,
      recommended_analyses: []
    };
    const fileSizeText = profile.file_size || (
      profile.file_size_bytes
        ? `${(profile.file_size_bytes / (1024 * 1024)).toFixed(2)} MB`
        : 'Ready'
    );

    // Fill metadata fields
    document.getElementById('profileFileName').textContent = profile.file_name || sessionStorage.getItem('shopscope_active_csv_name') || 'dataset.csv';
    document.getElementById('profileFileSize').textContent = fileSizeText;
    document.getElementById('profileTotalRows').textContent = (profile.total_rows || 0).toLocaleString();
    document.getElementById('profileTotalCols').textContent = profile.total_columns || (profile.columns || []).length;
    document.getElementById('profileMemory').textContent = profile.memory_usage || 'Optimized';
    document.getElementById('profileDuplicates').textContent = profile.duplicate_rows !== undefined ? profile.duplicate_rows : 0;
    document.getElementById('profileHealthScore').textContent = healthScore + '%';

    // Health score meter styling
    const healthBar = document.getElementById('profileHealthBar');
    if (healthBar) {
      healthBar.style.width = healthScore + '%';
      if (healthScore >= 85) {
        healthBar.style.backgroundColor = '#10b981';
      } else if (healthScore >= 65) {
        healthBar.style.backgroundColor = '#f59e0b';
      } else {
        healthBar.style.backgroundColor = '#ef4444';
      }
    }

    // Domain Info
    const domainBadge = document.getElementById('profileDomainBadge');
    if (domainBadge) {
      domainBadge.innerHTML = `<i class="${domainObj.icon || 'fa-solid fa-table'}"></i> ${escapeHtml(domainObj.domain || 'General Dataset')} <span style="opacity: 0.8; font-size: 0.8em;">(${domainObj.confidence || 75}% Match)</span>`;
    }

    // Column breakdown pills
    const colBreakdown = document.getElementById('profileColBreakdown');
    if (colBreakdown) {
      colBreakdown.innerHTML = `
        <span class="col-badge col-badge-num"><i class="fa-solid fa-hashtag"></i> ${colCounts.numerical || 0} Numerical</span>
        <span class="col-badge col-badge-cat"><i class="fa-solid fa-font"></i> ${colCounts.categorical || 0} Categorical</span>
        <span class="col-badge col-badge-date"><i class="fa-solid fa-calendar-days"></i> ${colCounts.datetime || 0} Datetime</span>
        <span class="col-badge col-badge-id"><i class="fa-solid fa-key"></i> ${colCounts.identifier || 0} Identifier</span>
      `;
    }

    // Recommended analyses
    const recList = document.getElementById('profileRecommendedAnalyses');
    if (recList && Array.isArray(domainObj.recommended_analyses)) {
      recList.innerHTML = domainObj.recommended_analyses.map(item => `
        <li style="display: flex; align-items: center; gap: 0.5rem; font-size: 0.9rem; color: var(--text-main);">
          <i class="fa-solid fa-circle-check" style="color: var(--accent);"></i> ${escapeHtml(typeof item === 'string' ? item : (item.title || ''))}
        </li>
      `).join('');
    }

    // Columns schema tags list
    const schemaList = document.getElementById('profileColumnsList');
    if (schemaList && profile.columns) {
      schemaList.innerHTML = profile.columns.map(col => {
        let badgeType = 'col-badge-text';
        let icon = 'fa-align-left';
        if (col.type === 'numerical') { badgeType = 'col-badge-num'; icon = 'fa-hashtag'; }
        else if (col.type === 'categorical') { badgeType = 'col-badge-cat'; icon = 'fa-font'; }
        else if (col.type === 'datetime') { badgeType = 'col-badge-date'; icon = 'fa-calendar-days'; }
        else if (col.type === 'identifier') { badgeType = 'col-badge-id'; icon = 'fa-key'; }

        return `
          <div style="background: var(--bg-body); border: 1px solid var(--border); border-radius: var(--radius-sm); padding: 0.5rem 0.75rem; display: flex; align-items: center; justify-content: space-between; font-size: 0.85rem;">
            <span style="font-weight: 600; color: var(--text-main);">${escapeHtml(col.name)}</span>
            <span class="col-badge ${badgeType}"><i class="fa-solid ${icon}"></i> ${col.type}</span>
          </div>
        `;
      }).join('');
    }

    // Data Preview Table
    const tableHeader = document.getElementById('previewTableHeader');
    const tableBody = document.getElementById('previewTableBody');

    if (tableHeader && tableBody && profile.columns && profile.preview_rows) {
      // Build Headers
      tableHeader.innerHTML = profile.columns.map(col => {
        let badgeType = 'col-badge-text';
        if (col.type === 'numerical') badgeType = 'col-badge-num';
        else if (col.type === 'categorical') badgeType = 'col-badge-cat';
        else if (col.type === 'datetime') badgeType = 'col-badge-date';
        else if (col.type === 'identifier') badgeType = 'col-badge-id';

        return `
          <th>
            <div>${escapeHtml(col.name)}</div>
            <span class="col-badge ${badgeType}" style="font-size: 0.65rem; margin-top: 0.2rem;">${col.type}</span>
          </th>
        `;
      }).join('');

      // Build Rows
      tableBody.innerHTML = profile.preview_rows.map(row => {
        return `
          <tr>
            ${profile.columns.map(col => `<td>${escapeHtml(String(row[col.name] !== undefined ? row[col.name] : '-'))}</td>`).join('')}
          </tr>
        `;
      }).join('');
    }
  }

  function escapeHtml(str) {
    if (!str) return '';
    return str.replace(/[&<>'"]/g, 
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
