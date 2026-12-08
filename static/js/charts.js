// 화면의 그래프(Chart.js)를 그리는 함수 모음. 색은 style.css의 테마와 맞춘다.
const INK_LINE = 'rgba(205, 212, 230, 0.12)';
const MUTE = '#9AA3B8';
const AMBER = '#F2B33D';
const VELVET = '#C8344F';
const SERIES = ['#F2B33D', '#C8344F', '#5FB3B3', '#B6A0E0', '#E8E0C8'];

Chart.defaults.color = MUTE;
Chart.defaults.font.family = "Pretendard, 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif";
Chart.defaults.borderColor = INK_LINE;

const fmt = (v) => Number(v).toLocaleString('ko-KR');
const man = (v) => (v >= 10000 ? Math.round(v / 10000).toLocaleString('ko-KR') + '만' : fmt(v));

// 영화 상세: 일별 관객수(막대) + 순위(선, 1위가 위로 오도록 축을 뒤집음)
function dailyChart(el, d) {
  new Chart(el, {
    type: 'bar',
    data: {
      labels: d.labels,
      datasets: [
        { type: 'bar', label: '그날 관객수', data: d.audi, backgroundColor: AMBER, yAxisID: 'y', borderRadius: 2 },
        { type: 'line', label: '순위', data: d.rank, borderColor: VELVET, backgroundColor: VELVET,
          pointRadius: d.labels.length > 40 ? 0 : 3, borderWidth: 2, stepped: true, yAxisID: 'yRank' },
      ],
    },
    options: {
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      scales: {
        x: { ticks: { maxTicksLimit: 8 }, grid: { display: false } },
        y: { position: 'left', ticks: { callback: man }, title: { display: true, text: '관객수' } },
        yRank: { position: 'right', reverse: true, min: 0, max: 11,
             ticks: { stepSize: 1, callback: (v) => (v >= 1 && v <= 10 ? v + '위' : '') },
             grid: { display: false }, title: { display: true, text: '순위' } },
      },
      plugins: {
        tooltip: { callbacks: { label: (c) => c.dataset.yAxisID === 'yRank' ? `순위 ${c.raw}위` : `관객 ${fmt(c.raw)}명` } },
      },
    },
  });
}

// 막대그래프: horizontal=true면 가로 막대 (장르별 집계), false면 세로 막대 (영화인 작품별)
function barChart(el, labels, values, horizontal) {
  new Chart(el, {
    type: 'bar',
    data: { labels, datasets: [{ label: '관객 합계', data: values, backgroundColor: AMBER, borderRadius: 2 }] },
    options: {
      maintainAspectRatio: false,
      indexAxis: horizontal ? 'y' : 'x',
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => `${fmt(c.raw)}명` } } },
      scales: horizontal
        ? { x: { ticks: { callback: man } }, y: { grid: { display: false }, ticks: { autoSkip: false, font: { size: 11 } } } }
        : { y: { ticks: { callback: man } }, x: { grid: { display: false }, ticks: { maxRotation: 50, autoSkip: false } } },
    },
  });
}

// 장르별 흥행: 상위 5개 장르의 월별 관객 추이 (선 그래프)
function trendChart(el, t) {
  new Chart(el, {
    type: 'line',
    data: {
      labels: t.months,
      datasets: t.series.map((s, i) => ({
        label: s.name, data: s.data, borderColor: SERIES[i], backgroundColor: SERIES[i],
        tension: 0.25, pointRadius: 2, borderWidth: 2,
      })),
    },
    options: {
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      scales: { y: { ticks: { callback: man } }, x: { grid: { display: false } } },
      plugins: { tooltip: { callbacks: { label: (c) => `${c.dataset.label} ${fmt(c.raw)}명` } } },
    },
  });
}
