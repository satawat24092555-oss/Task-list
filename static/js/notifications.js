document.addEventListener('DOMContentLoaded', function () {

  // ================================
  //   ธีม (Light / Dark) - เก็บเฉพาะบนเบราว์เซอร์นี้
  // ================================
  var themeLightBtn = document.getElementById('theme-light-btn');
  var themeDarkBtn = document.getElementById('theme-dark-btn');

  function updateThemeButtons(theme) {
    if (themeLightBtn && themeDarkBtn) {
      themeLightBtn.classList.toggle('active', theme === 'light');
      themeDarkBtn.classList.toggle('active', theme === 'dark');
    }
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('theme', theme);
    updateThemeButtons(theme);
  }

  updateThemeButtons(localStorage.getItem('theme') || 'light');

  if (themeLightBtn) themeLightBtn.addEventListener('click', function () { applyTheme('light'); });
  if (themeDarkBtn) themeDarkBtn.addEventListener('click', function () { applyTheme('dark'); });

  // ================================
  //   ติดตั้งเป็นแอปบนมือถือได้ (PWA แบบเบาๆ)
  // ================================
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/static/js/sw.js')
      .catch(function () { /* เงียบไว้ถ้าลงทะเบียนไม่สำเร็จ ไม่กระทบการใช้งานหลัก */ });
  }

  // ================================
  //   สิทธิ์การแจ้งเตือนของเบราว์เซอร์
  // ================================
  var enableBtn = document.getElementById('enable-notif-btn');
  var statusText = document.getElementById('notif-status-text');

  function refreshStatusText() {
    if (!statusText) return;
    if (!('Notification' in window)) {
      statusText.textContent = 'เบราว์เซอร์นี้ไม่รองรับการแจ้งเตือน (เช่น iOS Safari แบบเปิดในเบราว์เซอร์ธรรมดา)';
    } else if (Notification.permission === 'granted') {
      statusText.textContent = 'เปิดการแจ้งเตือนแล้ว ✅';
    } else if (Notification.permission === 'denied') {
      statusText.textContent = 'การแจ้งเตือนถูกปิดกั้น กรุณาเปิดในตั้งค่าเบราว์เซอร์';
    } else {
      statusText.textContent = 'ยังไม่ได้เปิดการแจ้งเตือน';
    }
  }
  refreshStatusText();

  if (enableBtn) {
    enableBtn.addEventListener('click', function () {
      if (!('Notification' in window)) return;
      Notification.requestPermission().then(function () {
        refreshStatusText();
        checkDueTasks();
      });
    });
  }

  // ================================
  //   เช็คงานที่ใกล้/ถึง/เลยกำหนดส่ง
  //   ใช้ตรรกะเดียวกับ notifier.py (สถานะ: due_in_N / due_today / overdue)
  //   กันแจ้งซ้ำโดยเก็บ "สถานะล่าสุดที่แจ้งไปแล้ว" ต่อ 1 งาน ไว้ใน localStorage
  // ================================
  var tasksDataEl = document.getElementById('tasks-data');
  var subjectsData = [];
  if (tasksDataEl) {
    try {
      subjectsData = JSON.parse(tasksDataEl.textContent);
    } catch (e) {
      subjectsData = [];
    }
  }

  var notifyThreshold = parseInt(document.body.dataset.notifyDays || '1', 10);

  var NOTIF_STATE_KEY = 'notifState';
  function loadNotifState() {
    try {
      return JSON.parse(localStorage.getItem(NOTIF_STATE_KEY) || '{}');
    } catch (e) {
      return {};
    }
  }
  function saveNotifState(state) {
    localStorage.setItem(NOTIF_STATE_KEY, JSON.stringify(state));
  }

  function parseDueDate(due) {
    if (!due) return null;
    var d = new Date(due + 'T00:00:00'); // คาดว่าเป็นรูปแบบ YYYY-MM-DD จาก input type="date"
    return isNaN(d.getTime()) ? null : d;
  }

  // คำนวณ "สถานะ" ของงาน: null = ไม่ต้องแจ้ง, 'overdue' / 'due_today' / 'due_in_N'
  function computeStatus(dueStr, today, threshold) {
    var due = parseDueDate(dueStr);
    if (!due) return null; // ไม่มีกำหนด -> ไม่แจ้ง

    var diffDays = Math.round((due - today) / 86400000);

    if (diffDays < 0) return 'overdue';
    if (diffDays === 0) return 'due_today';
    if (diffDays <= threshold) return 'due_in_' + diffDays;
    return null; // ยังไม่ถึงช่วงที่ต้องแจ้งเตือน
  }

  function statusMessage(status, taskName, subjectName) {
    if (status === 'overdue') {
      return { title: 'เลยกำหนดส่งงานแล้ว', body: taskName + ' (' + subjectName + ') เลยกำหนดส่งงานแล้ว' };
    }
    if (status === 'due_today') {
      return { title: 'งานถึงเวลาต้องส่งวันนี้!!!', body: taskName + ' (' + subjectName + ') ต้องส่งวันนี้' };
    }
    if (status && status.indexOf('due_in_') === 0) {
      var daysLeft = status.split('_').pop();
      return { title: 'งานใกล้ถึงวันที่ต้องส่งแล้ว!!!', body: taskName + ' (' + subjectName + ') เหลืออีก ' + daysLeft + ' วัน' };
    }
    return null;
  }

  function checkDueTasks() {
    if (!('Notification' in window) || Notification.permission !== 'granted') return;

    var today = new Date();
    today.setHours(0, 0, 0, 0);

    var state = loadNotifState();
    var changed = false;

    subjectsData.forEach(function (subject) {
      var subjectName = subject.subject || '';
      (subject.task || []).forEach(function (task) {
        var key = subjectName + '|' + (task.name || '');

        // ทำเสร็จแล้ว -> ไม่แจ้งเตือน (และล้างสถานะเก่าไว้ เผื่อภายหลังถูกติ๊กกลับมายังไม่เสร็จ)
        if (task.done) {
          if (state[key]) { delete state[key]; changed = true; }
          return;
        }

        var status = computeStatus(task.due, today, notifyThreshold);

        // ไม่มีกำหนด หรือยังไม่ถึงช่วงแจ้งเตือน -> ไม่แจ้ง
        if (!status) {
          if (state[key]) { delete state[key]; changed = true; }
          return;
        }

        // เคยแจ้งสถานะนี้ไปแล้ว -> ไม่แจ้งซ้ำ
        if (state[key] === status) return;

        var msg = statusMessage(status, task.name || '', subjectName);
        if (msg) {
          try {
            new Notification(msg.title, { body: msg.body, tag: key });
          } catch (e) { /* บางเบราว์เซอร์อาจ block ได้ ข้ามไปเงียบๆ */ }
          state[key] = status;
          changed = true;
        }
      });
    });

    if (changed) saveNotifState(state);
  }

  checkDueTasks();
  // เช็คซ้ำเป็นระยะขณะแท็บนี้ยังเปิดอยู่ (ย่อ/สลับแท็บได้) - ไม่ได้แจ้งซ้ำเพราะกันด้วยสถานะข้างบนแล้ว
  setInterval(checkDueTasks, 5 * 60 * 1000);
});
