/**
 * ShopScope Theme Switcher (Light / Dark Mode)
 * Persists user preference via localStorage and updates CSS custom properties.
 */
(() => {
  const THEME_KEY = 'shopscope_theme';
  
  function getPreferredTheme() {
    const saved = localStorage.getItem(THEME_KEY);
    if (saved === 'dark' || saved === 'light') return saved;
    // Check system preference
    if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
      return 'dark';
    }
    return 'light';
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem(THEME_KEY, theme);
    
    // Update theme toggle icon if button exists
    const btn = document.getElementById('themeToggleBtn');
    if (btn) {
      const icon = btn.querySelector('i');
      if (icon) {
        if (theme === 'dark') {
          icon.className = 'fa-solid fa-sun';
          btn.setAttribute('title', 'Switch to Light Mode');
          btn.setAttribute('aria-label', 'Switch to Light Mode');
        } else {
          icon.className = 'fa-solid fa-moon';
          btn.setAttribute('title', 'Switch to Dark Mode');
          btn.setAttribute('aria-label', 'Switch to Dark Mode');
        }
      }
    }

    // Trigger custom event for Chart.js or other reactive components
    window.dispatchEvent(new CustomEvent('shopscope-theme-changed', { detail: { theme } }));
  }

  // Apply immediately before DOM renders to prevent white flash
  const initialTheme = getPreferredTheme();
  document.documentElement.setAttribute('data-theme', initialTheme);

  document.addEventListener('DOMContentLoaded', () => {
    applyTheme(getPreferredTheme());

    const toggleBtn = document.getElementById('themeToggleBtn');
    if (toggleBtn) {
      toggleBtn.addEventListener('click', () => {
        const current = document.documentElement.getAttribute('data-theme') || 'light';
        const next = current === 'dark' ? 'light' : 'dark';
        applyTheme(next);
        if (window.showToast) {
          window.showToast(`Switched to ${next === 'dark' ? 'Dark' : 'Light'} theme`, 'info');
        }
      });
    }
  });

  window.ShopScopeTheme = {
    get: () => document.documentElement.getAttribute('data-theme') || 'light',
    set: (t) => applyTheme(t),
    toggle: () => {
      const current = document.documentElement.getAttribute('data-theme') || 'light';
      applyTheme(current === 'dark' ? 'light' : 'dark');
    }
  };
})();
