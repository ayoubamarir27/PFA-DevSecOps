document.querySelectorAll('[role="status"] button').forEach(button => {
  button.addEventListener('click', () => button.parentElement.remove());
});
