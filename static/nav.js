(function () {
  'use strict';
  var menu = document.querySelector('.mobile-menu');
  if (!menu) { return; }
  menu.addEventListener('toggle', function () {
    if (menu.open) {
      var first = menu.querySelector('a');
      if (first) { first.focus(); }
    }
  });
}());
