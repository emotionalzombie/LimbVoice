const paths = {
  bus:'M5 16V5q0-2 2-2h10q2 0 2 2v11q0 2-2 2H7q-2 0-2-2Zm0-6h14M8 14h1m6 0h1M7 18v3m10-3v3',
  signal:'M3 17v3m5-7v7m5-12v12m5-17v17',
  off:'m3 3 18 18M3 17v3m5-7v7m5-5v5m5-17v9',
  checked:'M20 12v7q0 2-2 2H5q-2 0-2-2V6q0-2 2-2h10m-7 7 4 4 9-10',
  map:'m2 5 6-3 8 3 6-3v16l-6 3-8-3-6 3Zm6-3v16m8-13v16',
  search:'M16 10a6 6 0 1 1-12 0 6 6 0 1 1 12 0Zm-2 5 6 6',
  message:'M3 11v-1q0-2 2-2h5l9-5v16l-9-5H5q-2 0-2-3Zm3 3 2 7h3l-1-7m0-6v6',
  wave:'M2 10v4m5-8v12m5-16v20m5-16v12m5-8v4',
  phones:'M4 15v-3a8 8 0 0 1 16 0v3M4 14h4v7H5q-1 0-1-2Zm16 0h-4v7h3q1 0 1-2Z',
  send:'m3 10 18-7-6 18-4-8Zm8 3L21 3',
  list:'M8 6h13M8 12h13M8 18h13M3 6h1m-1 6h1m-1 6h1',
};
export function icons() {
  for (const icon of document.querySelectorAll('[data-icon]')) {
    icon.setAttribute('aria-hidden','true');
    icon.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[icon.dataset.icon]+'"/></svg>';
  }
}
