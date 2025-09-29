/**
 * 설문 페이지 JavaScript 파일
 * 설문 작성 및 임시 저장 기능
 */

document.addEventListener('DOMContentLoaded', function() {
    const surveyForm = document.getElementById('survey-form');
    const saveButton = document.getElementById('save-progress');
    
    if (!surveyForm || !saveButton) return;
    
    // 임시 저장 기능
    saveButton.addEventListener('click', function() {
      // 폼 데이터 수집
      const formData = new FormData(surveyForm);
      
      // 현재 페이지 번호 가져오기
      const currentPage = formData.get('page');
      
      // 로컬 스토리지에 저장할 객체 생성
      const savedData = {
        page: currentPage,
        answers: {}
      };
      
      // 응답 데이터 추출
      for (const [key, value] of formData.entries()) {
        if (key.startsWith('q')) {
          savedData.answers[key] = value;
        }
      }
      
      // 로컬 스토리지에 저장
      localStorage.setItem('survey_temp_save', JSON.stringify(savedData));
      
      // 사용자에게 알림
      alert('설문 진행 상황이 임시 저장되었습니다. 나중에 이어서 작성할 수 있습니다.');
    });
    
    // 저장된 데이터 로드 (페이지 로드 시)
    const loadSavedData = function() {
      const savedDataString = localStorage.getItem('survey_temp_save');
      if (!savedDataString) return;
      
      try {
        const savedData = JSON.parse(savedDataString);
        const currentPage = surveyForm.querySelector('input[name="page"]').value;
        
        // 현재 페이지와 저장된 페이지가 일치할 경우에만 데이터 로드
        if (savedData.page === currentPage) {
          // 저장된 응답으로 폼 채우기
          for (const key in savedData.answers) {
            if (key.startsWith('q')) {
              const radioButton = document.querySelector(`input[name="${key}"][value="${savedData.answers[key]}"]`);
              if (radioButton) {
                radioButton.checked = true;
              }
            }
          }
        }
      } catch (e) {
        console.error('임시 저장 데이터 로드 실패:', e);
      }
    };
    
    // 페이지 로드 시 저장된 데이터 불러오기
    loadSavedData();
    
    // 폼 제출 전 유효성 검사
    surveyForm.addEventListener('submit', function(event) {
      // 모든 라디오 버튼 그룹이 선택되었는지 확인
      const questions = document.querySelectorAll('.question-card');
      let allAnswered = true;
      
      questions.forEach(question => {
        const questionId = question.querySelector('.question-text').textContent.match(/Q(\d+):/)[1];
        const radioButtons = question.querySelectorAll(`input[name="q${questionId}"]`);
        const isAnswered = Array.from(radioButtons).some(radio => radio.checked);
        
        if (!isAnswered) {
          allAnswered = false;
          question.classList.add('unanswered');
        } else {
          question.classList.remove('unanswered');
        }
      });
      
      if (!allAnswered) {
        event.preventDefault();
        alert('모든 질문에 답변해주세요.');
        
        // 첫 번째 미응답 질문으로 스크롤
        const firstUnanswered = document.querySelector('.unanswered');
        if (firstUnanswered) {
          firstUnanswered.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
      }
    });
  });