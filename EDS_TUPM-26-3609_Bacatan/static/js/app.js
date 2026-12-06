// Small helper: add a "Show" button next to password boxes (interface only).
document.querySelectorAll('input[type="password"]').forEach(function (box) {
  var button = document.createElement('button');
  button.type = 'button';
  button.textContent = 'Show';
  button.className = 'btn small ghost';
  button.style.marginTop = '6px';
  button.addEventListener('click', function () {
    var hidden = box.type === 'password';
    box.type = hidden ? 'text' : 'password';
    button.textContent = hidden ? 'Hide' : 'Show';
  });
  box.insertAdjacentElement('afterend', button);
});
