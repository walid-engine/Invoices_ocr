(function(){
  const drop = document.getElementById('dropzone');
  const form = document.getElementById('upload-form');
  const input = form.querySelector('input[type=file]');

  const openPicker = () => input.click();

  ;['dragenter','dragover'].forEach(evt => drop.addEventListener(evt, e => {
    e.preventDefault(); e.stopPropagation();
    drop.classList.add('dragover');
  }));

  ;['dragleave','drop'].forEach(evt => drop.addEventListener(evt, e => {
    e.preventDefault(); e.stopPropagation();
    drop.classList.remove('dragover');
  }));

  drop.addEventListener('drop', e => {
    const files = e.dataTransfer.files;
    if (files && files.length) {
      input.files = files;
      form.submit();
    }
  });

  drop.addEventListener('click', openPicker);
})();
