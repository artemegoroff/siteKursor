(() => {
    const scene = document.querySelector('[data-error-animation]');
    const button = scene?.querySelector('.animation-toggle');
    if (!button) return;

    button.hidden = false;
    button.addEventListener('click', () => {
        const paused = scene.classList.toggle('is-paused');
        button.setAttribute('aria-pressed', String(paused));
        button.textContent = paused ? 'Продолжить анимацию' : 'Остановить анимацию';
    });
})();
