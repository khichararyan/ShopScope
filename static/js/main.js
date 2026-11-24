/**
 * ShopScope - Main Application JavaScript
 */

document.addEventListener('DOMContentLoaded', () => {
  // Global toast notification system
  window.showToast = function(message, type = 'info') {
    let container = document.getElementById('toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toast-container';
      container.style.cssText = `
        position: fixed;
        bottom: 24px;
        right: 24px;
        z-index: 9999;
        display: flex;
        flex-direction: column;
        gap: 10px;
      `;
      document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    const colors = {
      info: '#4f46e5',
      success: '#10b981',
      warning: '#f59e0b',
      error: '#ef4444'
    };

    toast.style.cssText = `
      background: #ffffff;
      color: #0f172a;
      padding: 12px 20px;
      border-radius: 8px;
      border-left: 4px solid ${colors[type] || colors.info};
      box-shadow: 0 10px 15px -3px rgba(0,0,0,0.1);
      font-size: 0.9rem;
      font-weight: 500;
      opacity: 0;
      transform: translateY(10px);
      transition: all 0.25s ease;
      display: flex;
      align-items: center;
      gap: 10px;
    `;

    toast.innerHTML = `<span>${message}</span>`;
    container.appendChild(toast);

    requestAnimationFrame(() => {
      toast.style.opacity = '1';
      toast.style.transform = 'translateY(0)';
    });

    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(10px)';
      setTimeout(() => toast.remove(), 300);
    }, 3500);
  };
});
