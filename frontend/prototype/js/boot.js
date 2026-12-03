if (new URLSearchParams(location.search).get('layout') !== 'classic') {
  document.documentElement.classList.add('layout-preview');
}
/* ?embed=1: PROOF opened as an overlay inside the national app (iframe). See the bridge at the end of the script. */
if (new URLSearchParams(location.search).get('embed') === '1') document.documentElement.classList.add('embed');
