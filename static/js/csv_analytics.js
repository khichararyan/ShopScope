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

  /**
   * Uploads user CSV file
   */
  function handleFileUpload(file) {
    if (!file.name.toLowerCase().endsWith('.csv')) {
      showStatus('Invalid file format. Please upload a .csv file.', 'danger');
      return;
    }

    if (file.size > 16 * 1024 * 1024) {
      showStatus('File size exceeds 16 MB limit. Please select a smaller dataset.', 'danger');
      return;
    }

    // Cache file content in browser sessionStorage for resilience across serverless containers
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

    fetch('/csv-analytics/upload', {
      method: 'POST',
      body: formData
    })
      .then(res => res.json())
      .then(data => {
        if (data.success) {
          showStatus(`Successfully loaded and analyzed <strong>${escapeHtml(data.original_name)}</strong>!`, 'success');
          renderDatasetProfile(data.profile);
        } else {
          showStatus(`Error: ${data.error || 'Failed to process CSV'}`, 'danger');
        }
      })
      .catch(err => {
        console.error('Upload error:', err);
        showStatus('Network error while uploading CSV dataset.', 'danger');
      });
  }

  /**
   * Loads a pre-built sample dataset
   */
  function loadSampleDataset(sampleName, btn) {
    // Clear custom uploaded CSV cache so sample takes active precedence
    try {
      sessionStorage.removeItem('shopscope_active_csv_content');
      sessionStorage.removeItem('shopscope_active_csv_name');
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
   * Shows status message
   */
  function showStatus(message, type, loading = false) {
    if (!uploadStatus) return;
    uploadStatus.style.display = 'block';
    
    let alertClass = 'alert-info';
    let icon = 'fa-info-circle';
    if (type === 'success') { alertClass = 'alert-success'; icon = 'fa-circle-check'; }
    if (type === 'danger') { alertClass = 'alert-error'; icon = 'fa-triangle-exclamation'; }

    uploadStatus.innerHTML = `
      <div class="alert-box ${alertClass}" style="margin-top: 1.25rem;">
        <div style="display: flex; align-items: center; gap: 0.75rem;">
          <i class="fa-solid ${loading ? 'fa-spinner fa-spin' : icon}"></i>
          <span>${message}</span>
        </div>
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

    // Fill metadata fields
    document.getElementById('profileFileName').textContent = profile.file_name;
    document.getElementById('profileFileSize').textContent = profile.file_size;
    document.getElementById('profileTotalRows').textContent = profile.total_rows.toLocaleString();
    document.getElementById('profileTotalCols').textContent = profile.total_columns;
    document.getElementById('profileMemory').textContent = profile.memory_usage;
    document.getElementById('profileDuplicates').textContent = profile.duplicate_rows;
    document.getElementById('profileHealthScore').textContent = profile.health_score + '%';

    // Health score meter styling
    const healthBar = document.getElementById('profileHealthBar');
    if (healthBar) {
      healthBar.style.width = profile.health_score + '%';
      if (profile.health_score >= 85) {
        healthBar.style.backgroundColor = '#10b981';
      } else if (profile.health_score >= 65) {
        healthBar.style.backgroundColor = '#f59e0b';
      } else {
        healthBar.style.backgroundColor = '#ef4444';
      }
    }

    // Domain Info
    const domainBadge = document.getElementById('profileDomainBadge');
    if (domainBadge) {
      domainBadge.innerHTML = `<i class="${profile.domain.icon}"></i> ${profile.domain.domain} <span style="opacity: 0.8; font-size: 0.8em;">(${profile.domain.confidence}% Match)</span>`;
    }

    // Column breakdown pills
    const colBreakdown = document.getElementById('profileColBreakdown');
    if (colBreakdown) {
      colBreakdown.innerHTML = `
        <span class="col-badge col-badge-num"><i class="fa-solid fa-hashtag"></i> ${profile.column_counts.numerical} Numerical</span>
        <span class="col-badge col-badge-cat"><i class="fa-solid fa-font"></i> ${profile.column_counts.categorical} Categorical</span>
        <span class="col-badge col-badge-date"><i class="fa-solid fa-calendar-days"></i> ${profile.column_counts.datetime} Datetime</span>
        <span class="col-badge col-badge-id"><i class="fa-solid fa-key"></i> ${profile.column_counts.identifier} Identifier</span>
      `;
    }

    // Recommended analyses
    const recList = document.getElementById('profileRecommendedAnalyses');
    if (recList && profile.domain.recommended_analyses) {
      recList.innerHTML = profile.domain.recommended_analyses.map(item => `
        <li style="display: flex; align-items: center; gap: 0.5rem; font-size: 0.9rem; color: var(--text-main);">
          <i class="fa-solid fa-circle-check" style="color: var(--accent);"></i> ${item}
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
