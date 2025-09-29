/**
 * 메인 JavaScript 파일
 * 모든 페이지에서 공통으로 사용되는 기능
 */

document.addEventListener('DOMContentLoaded', function() {
    // 플래시 메시지 자동 숨김
    const flashMessages = document.querySelectorAll('.flash-message');
    if (flashMessages.length > 0) {
      flashMessages.forEach(message => {
        setTimeout(() => {
          message.style.opacity = '0';
          setTimeout(() => {
            message.style.display = 'none';
          }, 500);
        }, 3000);
      });
    }
    
    // 모바일 내비게이션 토글 (필요한 경우 추가)
    const navbarToggle = document.querySelector('.navbar-toggle');
    const navbarMenu = document.querySelector('.navbar-menu');
    
    if (navbarToggle && navbarMenu) {
      navbarToggle.addEventListener('click', function() {
        navbarMenu.classList.toggle('active');
      });
    }
    
    // 스크롤 이벤트 리스너 (필요한 경우 추가)
    window.addEventListener('scroll', function() {
      const navbar = document.querySelector('.navbar');
      if (window.scrollY > 50) {
        navbar.classList.add('scrolled');
      } else {
        navbar.classList.remove('scrolled');
      }
    });
  });
  