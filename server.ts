import path from 'node:path';
import express, { Request, Response } from 'express';
import {
  deleteAgendaItem,
  deleteCeramic,
  deleteContact,
  deleteLedgerEntry,
  deleteOrder,
  deleteReceivable,
  getAgendaItem,
  getCeramic,
  getContact,
  getDashboardStats,
  getDentist,
  getDentistReport,
  getDentists,
  getLedgerEntry,
  getLookups,
  getOrder,
  getPatient,
  getReceivable,
  getService,
  listAgenda,
  listCeramics,
  listContacts,
  listDentistSummaries,
  listLedger,
  listOrders,
  listPatients,
  listReceivables,
  listServices,
  markOrderDelivered,
  markReceivablePaid,
  parseValor,
  saveAgendaItem,
  saveCeramic,
  saveContact,
  saveDentist,
  saveLedgerEntry,
  saveLookupItem,
  saveOrder,
  savePatient,
  saveReceivable,
  saveService,
  searchPatients,
  toggleLookupActive,
  updateOrderWeights,
} from './src/store.js';

const PORT = Number(process.env.PORT) || 3000;
const app = express();

app.set('view engine', 'ejs');
app.set('views', path.resolve(process.cwd(), 'views'));
app.use(express.urlencoded({ extended: false }));
app.use(express.json());

function br(d: string | null | undefined): string {
  if (!d) return '';
  if (d.length >= 10 && d[4] === '-' && d[7] === '-') {
    return `${d.slice(8, 10)}/${d.slice(5, 7)}/${d.slice(0, 4)}`;
  }
  return d;
}

function money(v: string | number | null | undefined): string {
  const num = typeof v === 'number' ? v : parseValor(v);
  return num.toLocaleString('pt-BR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function formatHora(h: number | null | undefined): string {
  if (!h) return '';
  const fixed = h.toFixed(2).replace('.', ':');
  return fixed.padStart(5, '0');
}

app.locals.br = br;
app.locals.money = money;
app.locals.parseValor = parseValor;
app.locals.formatHora = formatHora;

app.get('/', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const cdent = typeof req.query.dentista === 'string' ? Number(req.query.dentista) || 0 : 0;
  const cpac = typeof req.query.paciente_id === 'string' ? Number(req.query.paciente_id) || 0 : 0;
  const scor = typeof req.query.cor === 'string' ? Number(req.query.cor) || 0 : 0;
  const cmetal = typeof req.query.metal === 'string' ? Number(req.query.metal) || 0 : 0;
  const de = typeof req.query.de === 'string' ? req.query.de.trim() : '';
  const ate = typeof req.query.ate === 'string' ? req.query.ate.trim() : '';

  const rawStatus = typeof req.query.status === 'string' ? req.query.status : 'todos';
  const status =
    rawStatus === 'pendentes' || rawStatus === 'sem_entrega' || rawStatus === 'entregues'
      ? rawStatus
      : 'todos';

  const rawOrdem = typeof req.query.ordem === 'string' ? req.query.ordem : 'recentes';
  const ordem =
    rawOrdem === 'antigos' || rawOrdem === 'maior_valor' || rawOrdem === 'menor_valor'
      ? rawOrdem
      : 'recentes';

  const rawP = typeof req.query.p === 'string' ? Number(req.query.p) : 1;
  const pg = Number.isFinite(rawP) && rawP >= 1 ? Math.floor(rawP) : 1;

  const result = listOrders({
    q,
    cdent,
    cpac,
    scor,
    cmetal,
    status,
    de,
    ate,
    ordem,
    page: pg,
    pageSize: 40,
  });
  const stats = getDashboardStats();
  const lookups = getLookups(false);

  res.render('lista', {
    nav: 'pedidos',
    breadcrumb: 'Livro de Registro',
    pageTitle: 'Livro de Registro — Evolução Prótese Dentária',
    r: result.rows,
    total: result.total,
    totalValorFiltrado: result.totalValorFiltrado,
    q,
    cdent,
    cpac,
    scor,
    cmetal,
    de,
    ate,
    status,
    ordem,
    pg,
    mais: result.mais,
    stats,
    dentistas: lookups.dentists,
    cores: lookups.colors,
    metais: lookups.metals,
  });
});

function renderOrderForm(res: Response, id?: number, presetCpac?: number) {
  const o = id !== undefined ? getOrder(id) : null;
  if (id !== undefined && !o) {
    res.status(404).send('Registro não encontrado.');
    return;
  }
  const hoje = new Date().toISOString().slice(0, 10);
  const lookups = getLookups(false);
  const presetPatient = !o && presetCpac ? getPatient(presetCpac) : null;

  res.render('form', {
    nav: o ? 'pedidos' : 'novo',
    breadcrumb: o ? `Livro de Registro / Registro #${o.id}` : 'Livro de Registro / Novo Pedido',
    pageTitle: o ? `Registro nº ${o.id} — Evolução` : 'Novo Pedido — Evolução',
    o,
    presetPatient,
    hoje,
    dentistas: lookups.dentists,
    cores: lookups.colors,
    antagonicos: lookups.antagonists,
    ceras: lookups.waxes,
    metais: lookups.metals,
  });
}

app.get('/pedido/novo', (req: Request, res: Response) => {
  const pacId = typeof req.query.paciente_id === 'string' ? Number(req.query.paciente_id) || 0 : 0;
  renderOrderForm(res, undefined, pacId || undefined);
});

app.get('/pedido/:id', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (!Number.isInteger(id) || id < 1) {
    res.status(404).send('Registro não encontrado.');
    return;
  }
  renderOrderForm(res, id);
});

app.post('/pedido/salvar', (req: Request, res: Response) => {
  const oid = saveOrder(req.body ?? {});
  const action = req.body?.acao === 'lista' ? 'lista' : 'nota';
  if (action === 'lista') {
    res.redirect('/');
    return;
  }
  res.redirect(`/nota/${oid}`);
});

app.post('/pedido/:id/entregar', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) markOrderDelivered(id);
  res.redirect(req.get('referer') || '/');
});

app.post('/pedido/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) deleteOrder(id);
  res.redirect('/');
});

app.get('/nota/:id', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (!Number.isInteger(id) || id < 1) {
    res.status(404).send('Nota não encontrada.');
    return;
  }
  const o = getOrder(id);
  if (!o) {
    res.status(404).send('Nota não encontrada.');
    return;
  }
  const debito = parseValor(typeof req.query.debito === 'string' ? req.query.debito : '0');
  const credito = parseValor(typeof req.query.credito === 'string' ? req.query.credito : '0');
  const rawFmt = typeof req.query.formato === 'string' ? req.query.formato : '2vias';
  const formato = rawFmt === 'a4' || rawFmt === 'a5' ? rawFmt : '2vias';
  const mostrarSpecs = req.query.specs === '1';
  const pesoGrama = typeof req.query.grama === 'string' ? req.query.grama : o.pesoGrama;
  const pesoPeca = typeof req.query.peca === 'string' ? req.query.peca : o.pesoPeca;

  res.render('nota', {
    o,
    debito,
    credito,
    formato,
    mostrarSpecs,
    pesoGrama,
    pesoPeca,
  });
});

app.post('/api/nota/:id/pesos', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (!Number.isInteger(id) || id < 1) {
    res.status(400).json({ ok: false });
    return;
  }
  updateOrderWeights(id, String(req.body?.pesoGrama ?? ''), String(req.body?.pesoPeca ?? ''));
  res.json({ ok: true });
});

app.get('/servicos', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const editId = typeof req.query.editar === 'string' ? Number(req.query.editar) || 0 : 0;
  const editService = editId ? getService(editId) : null;
  const rawP = typeof req.query.p === 'string' ? Number(req.query.p) : 1;
  const pg = Number.isFinite(rawP) && rawP >= 1 ? Math.floor(rawP) : 1;
  const { rows, total, mais } = listServices(q, pg, 50);

  res.render('servicos', {
    nav: 'servicos',
    breadcrumb: 'Peças e Serviços',
    pageTitle: 'Peças e Serviços — Evolução',
    q,
    pg,
    rows,
    total,
    mais,
    editService,
  });
});

app.post('/servicos/salvar', (req: Request, res: Response) => {
  saveService(
    req.body?.id,
    String(req.body?.desc1 ?? ''),
    String(req.body?.desc2 ?? '')
  );
  res.redirect('/servicos');
});

app.get('/dentistas', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const cid = typeof req.query.cid === 'string' ? req.query.cid.trim() : '';
  const comPendentes = req.query.pendentes === '1';
  const rawOrdem = typeof req.query.ordem === 'string' ? req.query.ordem : 'nome';
  const ordem =
    rawOrdem === 'codigo' || rawOrdem === 'pedidos' || rawOrdem === 'faturamento'
      ? rawOrdem
      : 'nome';
  const editId = typeof req.query.editar === 'string' ? Number(req.query.editar) || 0 : 0;
  const editDentist = editId ? getDentist(editId) : null;

  const { rows, cidades } = listDentistSummaries({ q, cid, comPendentes, ordem });
  res.render('dentistas', {
    nav: 'dentistas',
    breadcrumb: 'Dentistas e Clientes',
    pageTitle: 'Dentistas e Clientes — Evolução',
    q,
    cid,
    comPendentes,
    ordem,
    cidades,
    dentistas: rows,
    editDentist,
  });
});

app.post('/dentistas/salvar', (req: Request, res: Response) => {
  saveDentist(req.body ?? {});
  res.redirect('/dentistas');
});

app.get('/dentistas/:id/relatorio', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  const de = typeof req.query.de === 'string' ? req.query.de.trim() : '';
  const ate = typeof req.query.ate === 'string' ? req.query.ate.trim() : '';
  const report = getDentistReport(id, de, ate);
  if (!report.dentist) {
    res.status(404).send('Dentista não encontrado.');
    return;
  }
  res.render('dentista_relatorio', {
    nav: 'dentistas',
    breadcrumb: `Dentistas / ${report.dentist.nome}`,
    pageTitle: `Serviços · ${report.dentist.nome} — Evolução`,
    dentist: report.dentist,
    orders: report.orders,
    totalValor: report.totalValor,
    de,
    ate,
  });
});

app.get('/pacientes', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const rawFiltro = typeof req.query.f === 'string' ? req.query.f : 'todos';
  const filtro =
    rawFiltro === 'com_pedidos' || rawFiltro === 'sem_pedidos' ? rawFiltro : 'todos';
  const rawOrdem = typeof req.query.ordem === 'string' ? req.query.ordem : 'codigo_desc';
  const ordem =
    rawOrdem === 'nome' || rawOrdem === 'pedidos' ? rawOrdem : 'codigo_desc';
  const editId = typeof req.query.editar === 'string' ? Number(req.query.editar) || 0 : 0;
  const editPatient = editId ? getPatient(editId) : null;
  const rawP = typeof req.query.p === 'string' ? Number(req.query.p) : 1;
  const pg = Number.isFinite(rawP) && rawP >= 1 ? Math.floor(rawP) : 1;
  const { rows, total, mais } = listPatients(q, pg, 50, filtro, ordem);

  res.render('pacientes', {
    nav: 'pacientes',
    breadcrumb: 'Pacientes',
    pageTitle: 'Pacientes — Evolução',
    q,
    filtro,
    ordem,
    pg,
    rows,
    total,
    mais,
    editPatient,
  });
});

app.post('/pacientes/salvar', (req: Request, res: Response) => {
  savePatient(req.body?.id, String(req.body?.paciente ?? ''));
  res.redirect('/pacientes');
});

app.get('/tabelas', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim().toLowerCase() : '';
  const lookups = getLookups(true);
  const filteredColors = q
    ? lookups.colors.filter((c) => c.cor.toLowerCase().includes(q) || String(c.id) === q)
    : lookups.colors;

  res.render('tabelas', {
    nav: 'tabelas',
    breadcrumb: 'Tabelas Técnicas',
    pageTitle: 'Tabelas Técnicas — Evolução',
    q,
    lookups: { ...lookups, colors: filteredColors },
  });
});

app.post('/tabelas/salvar', (req: Request, res: Response) => {
  const tipo = req.body?.tipo;
  const id = req.body?.id;
  const nome = String(req.body?.nome ?? '');
  const ativo = req.body?.ativo !== '0';
  if (
    tipo === 'cor' ||
    tipo === 'metal' ||
    tipo === 'forma' ||
    tipo === 'anta' ||
    tipo === 'cera'
  ) {
    saveLookupItem(tipo, id, nome, ativo);
  }
  res.redirect('/tabelas');
});

app.post('/tabelas/alternar', (req: Request, res: Response) => {
  const tipo = req.body?.tipo;
  const id = Number(req.body?.id || 0);
  if ((tipo === 'cor' || tipo === 'metal' || tipo === 'forma') && id > 0) {
    toggleLookupActive(tipo, id);
  }
  res.redirect('/tabelas');
});

app.get('/financeiro', (req: Request, res: Response) => {
  const tab = req.query.tab === 'caixa' ? 'caixa' : 'receber';
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const recFilter =
    req.query.f === 'abertos' || req.query.f === 'pagos' ? req.query.f : 'todos';
  const ccli = typeof req.query.ccli === 'string' ? Number(req.query.ccli) || 0 : 0;
  const cfor = typeof req.query.cfor === 'string' ? Number(req.query.cfor) || 0 : 0;
  const codFilter = Number(req.query.cod || 0) || 0;
  const de = typeof req.query.de === 'string' ? req.query.de.trim() : '';
  const ate = typeof req.query.ate === 'string' ? req.query.ate.trim() : '';
  const editRecId = typeof req.query.editar_rec === 'string' ? Number(req.query.editar_rec) || 0 : 0;
  const editCaixaId = typeof req.query.editar_caixa === 'string' ? Number(req.query.editar_caixa) || 0 : 0;
  const hoje = new Date().toISOString().slice(0, 10);
  const lookups = getLookups(false);

  const receivables = listReceivables({ status: recFilter, ccli, cfor, q });
  const ledgerData = listLedger(codFilter, q, de, ate);

  res.render('financeiro', {
    nav: 'financeiro',
    breadcrumb: tab === 'caixa' ? 'Financeiro / Livro Caixa' : 'Financeiro / Contas a Receber',
    pageTitle: 'Financeiro & Livro Caixa — Evolução',
    tab,
    q,
    recFilter,
    ccli,
    cfor,
    codFilter,
    de,
    ate,
    hoje,
    receivables,
    editReceivable: editRecId ? getReceivable(editRecId) : null,
    editLedger: editCaixaId ? getLedgerEntry(editCaixaId) : null,
    ledger: ledgerData,
    dentistas: lookups.dentists,
    formas: lookups.paymentMethods,
  });
});

app.post('/financeiro/receber/salvar', (req: Request, res: Response) => {
  saveReceivable(req.body ?? {});
  res.redirect('/financeiro?tab=receber');
});

app.post('/financeiro/receber/:id/baixar', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) markReceivablePaid(id);
  res.redirect('/financeiro?tab=receber');
});

app.post('/financeiro/receber/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) deleteReceivable(id);
  res.redirect('/financeiro?tab=receber');
});

app.post('/financeiro/caixa/salvar', (req: Request, res: Response) => {
  saveLedgerEntry(req.body ?? {});
  res.redirect('/financeiro?tab=caixa');
});

app.post('/financeiro/caixa/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) deleteLedgerEntry(id);
  res.redirect('/financeiro?tab=caixa');
});

app.get('/agenda', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const cid = typeof req.query.cid === 'string' ? req.query.cid.trim() : '';
  const de = typeof req.query.de === 'string' ? req.query.de.trim() : '';
  const ate = typeof req.query.ate === 'string' ? req.query.ate.trim() : '';
  const tab =
    req.query.tab === 'telefones' || req.query.tab === 'ceramica'
      ? req.query.tab
      : 'agenda';

  const editAgendaId = typeof req.query.editar_agenda === 'string' ? Number(req.query.editar_agenda) || 0 : 0;
  const editContactId = typeof req.query.editar === 'string' ? Number(req.query.editar) || 0 : 0;
  const editCeramicId = typeof req.query.editar_ceramica === 'string' ? Number(req.query.editar_ceramica) || 0 : 0;

  const hoje = new Date().toISOString().slice(0, 10);
  const lookups = getLookups(false);

  res.render('agenda', {
    nav: 'agenda',
    breadcrumb:
      tab === 'telefones'
        ? 'Agenda & Fones / Telefones'
        : tab === 'ceramica'
          ? 'Agenda & Fones / Queima de Cerâmica'
          : 'Agenda & Fones / Compromissos',
    pageTitle: 'Agenda, Telefones & Cerâmica — Evolução',
    tab,
    q,
    cid,
    de,
    ate,
    hoje,
    agenda: listAgenda(q, de, ate),
    editAgenda: editAgendaId ? getAgendaItem(editAgendaId) : null,
    contacts: listContacts(q, cid),
    editContact: editContactId ? getContact(editContactId) : null,
    ceramics: listCeramics(q),
    editCeramic: editCeramicId ? getCeramic(editCeramicId) : null,
    dentistas: lookups.dentists,
    cores: lookups.colors,
  });
});

app.post('/agenda/salvar', (req: Request, res: Response) => {
  saveAgendaItem(req.body ?? {});
  res.redirect('/agenda?tab=agenda');
});

app.post('/agenda/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) deleteAgendaItem(id);
  res.redirect('/agenda?tab=agenda');
});

app.post('/agenda/contato/salvar', (req: Request, res: Response) => {
  saveContact(req.body ?? {});
  res.redirect('/agenda?tab=telefones');
});

app.post('/agenda/contato/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) deleteContact(id);
  res.redirect('/agenda?tab=telefones');
});

app.post('/agenda/ceramica/salvar', (req: Request, res: Response) => {
  saveCeramic(req.body ?? {});
  res.redirect('/agenda?tab=ceramica');
});

app.post('/agenda/ceramica/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) deleteCeramic(id);
  res.redirect('/agenda?tab=ceramica');
});

app.get('/api/pacientes', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q : '';
  res.json({ r: searchPatients(q) });
});

app.post('/sair', (_req: Request, res: Response) => {
  res.render('sair', {
    nav: '',
    breadcrumb: 'Sessão Encerrada',
    pageTitle: 'Sessão encerrada — Evolução',
  });
});

app.listen(PORT, '0.0.0.0', () => {
  console.log(`Evolução Lab listening on http://0.0.0.0:${PORT}`);
});
