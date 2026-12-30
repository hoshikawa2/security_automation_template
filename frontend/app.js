const messages = document.getElementById('messages');
const plan = document.getElementById('plan');
const logs = document.getElementById('logs');
const mode = document.getElementById('mode');
const approval = document.getElementById('approval');
const approveButton = document.getElementById('approve');
let pendingSession = null;
function add(role, text) { const el = document.createElement('div'); el.className = `message ${role}`; el.textContent = text; messages.appendChild(el); messages.scrollTop = messages.scrollHeight; }
async function send(text) {
  add('user', text); const gateway = document.getElementById('gateway').value.replace(/\/$/, ''); const session = document.getElementById('session').value || `global:security-${crypto.randomUUID()}`;
  try { const response = await fetch(`${gateway}/gateway/message`, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({channel: 'web', tenant_id: 'default', session_id: session, payload: {text, message: text, session_id: session, endpoint_id: document.getElementById('endpoint-id').value || null, identity_user_id: document.getElementById('identity-user-id').value || null}})}); const data = await response.json(); if (!response.ok) throw new Error(JSON.stringify(data)); renderResponse(data); if (data.metadata?.approval_available) { pendingSession = session; approval.hidden = false; approveButton.disabled = false; } } catch (error) { add('error', `Erro: ${error.message}`); }
}
function renderResponse(data) { add('agent', data.text || 'Resposta recebida'); mode.textContent = `MCP ativo: ${data.metadata?.mcp_mode || 'desconhecido'} | status: ${data.metadata?.final_status || 'n/a'} | etapa: ${data.metadata?.workflow_stage || 'n/a'}`; plan.textContent = JSON.stringify(data.metadata?.cognitive_plan || {}, null, 2); logs.textContent = [...(data.metadata?.workflow_steps || []), ...(data.metadata?.audit_logs || [])].join('\n'); if (!data.metadata?.approval_available) approval.hidden = true; }
approveButton.addEventListener('click', async () => { if (!pendingSession || approveButton.disabled) return; const gateway = document.getElementById('gateway').value.replace(/\/$/, ''); const session = pendingSession; pendingSession = null; approveButton.disabled = true; approval.hidden = true; try { const response = await fetch(`${gateway}/gateway/approve`, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({session_id: session, approved_by: 'demo-operator'})}); const data = await response.json(); if (!response.ok) throw new Error(JSON.stringify(data)); renderResponse(data); } catch (error) { add('error', `Erro na aprovação: ${error.message}`); } finally { approveButton.disabled = false; } });
document.querySelectorAll('button[data-text]').forEach((button) => button.addEventListener('click', () => send(button.dataset.text)));
