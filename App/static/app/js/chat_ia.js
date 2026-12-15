document.addEventListener('DOMContentLoaded', () => {
  const root = document.getElementById('codecop-chat');
  if (!root) return;
  const form = document.getElementById('chat-form');
  const input = document.getElementById('chat-input');
  const send = document.getElementById('chat-enviar');
  const log = document.getElementById('chat-mensagens');
  const error = document.getElementById('chat-erro');
  const clear = document.getElementById('chat-limpar');
  const welcome = log.innerHTML;
  const csrf = form.querySelector('[name=csrfmiddlewaretoken]').value;
  let busy = false;
  const idioma = () => localStorage.getItem('codecop-idioma') === 'en' ? 'en' : 'pt';
  const showError = (message) => { error.textContent = message; error.hidden = !message; };
  function addMessage(text, role) {
    const outer = document.createElement('div');
    outer.className = 'chat-ia-message ' + role;
    const bubble = document.createElement('div');
    bubble.className = 'chat-ia-bubble';
    bubble.textContent = text; // Nunca renderizar HTML retornado pela IA.
    outer.appendChild(bubble);
    log.appendChild(outer);
    log.scrollTop = log.scrollHeight;
    return outer;
  }
  async function ask(text) {
    if (busy || !text.trim()) return;
    busy = true;
    send.disabled = true;
    showError('');
    addMessage(text.trim(), 'user');
    const pending = addMessage(idioma() === 'en' ? 'Thinking...' : 'Pensando...', 'assistant');
    input.value = '';
    try {
      const response = await fetch(root.dataset.responder, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {'Content-Type':'application/json', 'X-CSRFToken':csrf},
        body: JSON.stringify({ mensagem:text.trim(), idioma:idioma() }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.erro || 'Falha na requisição.');
      pending.querySelector('.chat-ia-bubble').textContent = data.resposta;
    } catch (err) {
      pending.remove();
      showError(err.message);
    } finally { busy = false;send.disabled = false;input.focus(); }
  }
  form.addEventListener('submit', (event) => {event.preventDefault();ask(input.value);});
  input.addEventListener('keydown', (event) => {if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();ask(input.value);}});
  document.querySelectorAll('#chat-sugestoes button').forEach(button => button.addEventListener('click', () => ask(idioma()==='en' ? button.dataset.questionEn : button.dataset.questionPt)));
  clear.addEventListener('click', async () => {
    if (busy) return;
    try {
      const response = await fetch(root.dataset.limpar, {method:'POST', credentials:'same-origin', headers:{'X-CSRFToken':csrf}});
      if (!response.ok) throw new Error();
      log.innerHTML = welcome;
      const greet = log.querySelector('[data-pt][data-en]');
      if (greet) greet.textContent = idioma() === 'en' ? greet.dataset.en : greet.dataset.pt;
      showError('');
    } catch (_) { showError(idioma() === 'en' ? 'Unable to clear the conversation.' : 'Não foi possível limpar a conversa.'); }
  });
});
