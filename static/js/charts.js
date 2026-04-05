/**
 * PassProof – Charts JS (Chart.js wrapper)
 */
function initCharts(departmentData, eventVsIndividual, monthlyTrend) {
  // Bar chart – OD per department
  const deptCtx = document.getElementById('chart-department');
  if (deptCtx && departmentData) {
    new Chart(deptCtx, {
      type: 'bar',
      data: {
        labels: departmentData.map(d => d.department),
        datasets: [{
          label: 'OD Count',
          data: departmentData.map(d => d.count),
          backgroundColor: ['#7C3AED', '#2563EB', '#0D9E75', '#F59E0B', '#DC2626', '#16A34A'],
          borderRadius: 8,
          borderSkipped: false,
        }]
      },
      options: {
        responsive: true,
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, grid: { color: '#F3F4F6' } },
          x: { grid: { display: false } }
        }
      }
    });
  }

  // Pie chart – Event vs Individual
  const ratioCtx = document.getElementById('chart-ratio');
  if (ratioCtx && eventVsIndividual) {
    new Chart(ratioCtx, {
      type: 'doughnut',
      data: {
        labels: ['Event OD', 'Individual OD'],
        datasets: [{
          data: [eventVsIndividual.event, eventVsIndividual.individual],
          backgroundColor: ['#F59E0B', '#7C3AED'],
          borderWidth: 0,
        }]
      },
      options: {
        responsive: true,
        cutout: '65%',
        plugins: {
          legend: { position: 'bottom', labels: { padding: 20, font: { size: 12 } } }
        }
      }
    });
  }

  // Line chart – 6 month trend
  const trendCtx = document.getElementById('chart-trend');
  if (trendCtx && monthlyTrend) {
    new Chart(trendCtx, {
      type: 'line',
      data: {
        labels: monthlyTrend.map(m => m.month),
        datasets: [{
          label: 'OD Requests',
          data: monthlyTrend.map(m => m.count),
          borderColor: '#0D9E75',
          backgroundColor: 'rgba(13,158,117,0.1)',
          fill: true,
          tension: 0.4,
          pointRadius: 5,
          pointBackgroundColor: '#0D9E75',
        }]
      },
      options: {
        responsive: true,
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, grid: { color: '#F3F4F6' } },
          x: { grid: { display: false } }
        }
      }
    });
  }
}
