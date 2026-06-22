// Автоматическое скрытие сообщений
document.addEventListener('DOMContentLoaded', function() {
    const alerts = document.querySelectorAll('.alert');
    alerts.forEach(function(alert) {
        setTimeout(function() {
            alert.style.transition = 'opacity 0.5s';
            alert.style.opacity = '0';
            setTimeout(function() {
                alert.remove();
            }, 500);
        }, 5000);
    });
});

// Подтверждение удаления
document.addEventListener('click', function(e) {
    if (e.target.classList.contains('btn-danger') && e.target.closest('form')) {
        if (!confirm('Вы уверены, что хотите выполнить это действие?')) {
            e.preventDefault();
        }
    }
});