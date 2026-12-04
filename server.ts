import path from 'node:path';
import express, { Request, Response } from 'express';
import {
  deleteAgendaItem,
  deleteCeramic,
  deleteContact,
  deleteLedgerEntry,
  deleteOrder,
  deletePatient,
  deleteReceivable,
  deleteService,
  getAgendaItem,
  getCeramic,
  getContact,
  getContactCities,
  getDashboardStats,
  getDentist,
  getDentistReport,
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

const NOTICE_MAP: Record<string, string> = {
  salvo: 'Registro salvo com sucesso.',
  atualizado: 'Alterações gravadas com sucesso.',
  excluido: 'Registro excluído.',
  entregue: 'Pedido marcado como entregue hoje.',
  baixado: 'Recebimento baixado como pago.',
  alternado: 'Status atualizado na tabela técnica.',
};

function getNotice(req: Request): string {
  const key = typeof req.query.ok === 'string' ? req.query.ok : '';
  return NOTICE_MAP[key] ?? '';
}

function appendOkParam(target: string, okKey: string): string {
  if (!target.startsWith('/')) return `/?ok=${okKey}`;
  const url = new URL(target, 'http://localhost');
  url.searchParams.set('ok', okKey);
  return url.pathname + url.search;
}

function safeReferer(req: Request, fallback: string): string {
  const ref = req.get('referer');
  if (!ref) return fallback;
  try {
    const parsed = new URL(ref);
    return parsed.pathname + parsed.search;
  } catch {
    return fallback;
  }
}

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

// ---------------------------------------------------------------------------
// Livro de Registro (Pedidos)
// ---------------------------------------------------------------------------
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
  const filterPatient = cpac ? getPatient(cpac) : null;
  const filterDentist = cdent ? getDentist(cdent) : null;

  res.render('lista', {
    nav: 'pedidos',
    breadcrumb: 'Livro de Registro',
    pageTitle: 'Livro de Registro — Evolução Lab',
    notice: getNotice(req),
    r: result.rows,
    total: result.total,
    totalValorFiltrado: result.totalValorFiltrado,
    q,
    cdent,
    cpac,
    filterPatient,
    filterDentist,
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

function renderOrderForm(
  res: Response,
  id?: number,
  presetCpac?: number,
  presetServiceId?: number,
  presetDentistId?: number
) {
  const o = id !== undefined ? getOrder(id) : null;
  if (id !== undefined && !o) {
    res.status(404).send('Registro não encontrado.');
    return;
  }
  const hoje = new Date().toISOString().slice(0, 10);
  const lookups = getLookups(false);
  const presetPatient = !o && presetCpac ? getPatient(presetCpac) : null;
  const presetService = !o && presetServiceId ? getService(presetServiceId) : null;
  const presetDentist = !o && presetDentistId ? getDentist(presetDentistId) : null;

  res.render('form', {
    nav: o ? 'pedidos' : 'novo',
    breadcrumb: o ? `Livro de Registro / Registro #${o.id}` : 'Livro de Registro / Novo Pedido',
    pageTitle: o ? `Registro nº ${o.id} — Evolução Lab` : 'Novo Pedido — Evolução Lab',
    notice: '',
    o,
    presetPatient,
    presetService,
    presetDentist,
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
  const svcId = typeof req.query.servico_id === 'string' ? Number(req.query.servico_id) || 0 : 0;
  const dentId = typeof req.query.dentista_id === 'string' ? Number(req.query.dentista_id) || 0 : 0;
  renderOrderForm(res, undefined, pacId || undefined, svcId || undefined, dentId || undefined);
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
    res.redirect('/?ok=salvo');
    return;
  }
  res.redirect(`/nota/${oid}`);
});

app.post('/pedido/:id/entregar', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) markOrderDelivered(id);
  res.redirect(appendOkParam(safeReferer(req, '/'), 'entregue'));
});

app.post('/pedido/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) deleteOrder(id);
  res.redirect('/?ok=excluido');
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

// ---------------------------------------------------------------------------
// Peças e Serviços
// ---------------------------------------------------------------------------
app.get('/servicos', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const rawFiltro = typeof req.query.f === 'string' ? req.query.f : 'todos';
  const filtro = rawFiltro === 'usados' || rawFiltro === 'sem_uso' ? rawFiltro : 'todos';
  const rawOrdem = typeof req.query.ordem === 'string' ? req.query.ordem : 'codigo_desc';
  const ordem =
    rawOrdem === 'usos' || rawOrdem === 'valor' || rawOrdem === 'nome'
      ? rawOrdem
      : 'codigo_desc';
  const editId = typeof req.query.editar === 'string' ? Number(req.query.editar) || 0 : 0;
  const editService = editId ? getService(editId) : null;
  const rawP = typeof req.query.p === 'string' ? Number(req.query.p) : 1;
  const pg = Number.isFinite(rawP) && rawP >= 1 ? Math.floor(rawP) : 1;
  const { rows, total, mais, summary } = listServices(q, pg, 50, filtro, ordem);

  res.render('servicos', {
    nav: 'servicos',
    breadcrumb: 'Peças e Serviços',
    pageTitle: 'Peças e Serviços — Evolução Lab',
    notice: getNotice(req),
    q,
    filtro,
    ordem,
    pg,
    rows,
    total,
    mais,
    summary,
    editService,
  });
});

app.post('/servicos/salvar', (req: Request, res: Response) => {
  saveService(
    req.body?.id,
    String(req.body?.desc1 ?? ''),
    String(req.body?.desc2 ?? '')
  );
  res.redirect('/servicos?ok=salvo');
});

app.post('/servicos/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) deleteService(id);
  res.redirect(appendOkParam(safeReferer(req, '/servicos'), 'excluido'));
});

// ---------------------------------------------------------------------------
// Dentistas e Relatório Individual
// ---------------------------------------------------------------------------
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

  const { rows, cidades, summary } = listDentistSummaries({ q, cid, comPendentes, ordem });
  res.render('dentistas', {
    nav: 'dentistas',
    breadcrumb: 'Dentistas e Clientes',
    pageTitle: 'Dentistas e Clientes — Evolução Lab',
    notice: getNotice(req),
    q,
    cid,
    comPendentes,
    ordem,
    cidades,
    dentistas: rows,
    summary,
    editDentist,
  });
});

app.post('/dentistas/salvar', (req: Request, res: Response) => {
  saveDentist(req.body ?? {});
  res.redirect('/dentistas?ok=salvo');
});

app.get('/dentistas/:id/relatorio', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  const de = typeof req.query.de === 'string' ? req.query.de.trim() : '';
  const ate = typeof req.query.ate === 'string' ? req.query.ate.trim() : '';
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const rawStatus = typeof req.query.status === 'string' ? req.query.status : 'todos';
  const status = rawStatus === 'pendentes' || rawStatus === 'entregues' ? rawStatus : 'todos';

  const report = getDentistReport(id, de, ate, q, status);
  if (!report.dentist) {
    res.status(404).send('Dentista não encontrado.');
    return;
  }
  res.render('dentista_relatorio', {
    nav: 'dentistas',
    breadcrumb: `Dentistas / ${report.dentist.nome}`,
    pageTitle: `Serviços · ${report.dentist.nome} — Evolução Lab`,
    notice: getNotice(req),
    dentist: report.dentist,
    orders: report.orders,
    totalValor: report.totalValor,
    summary: report.summary,
    de,
    ate,
    q,
    status,
  });
});

// ---------------------------------------------------------------------------
// Pacientes
// ---------------------------------------------------------------------------
app.get('/pacientes', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const rawFiltro = typeof req.query.f === 'string' ? req.query.f : 'todos';
  const filtro =
    rawFiltro === 'com_pedidos' || rawFiltro === 'sem_pedidos' ? rawFiltro : 'todos';
  const rawOrdem = typeof req.query.ordem === 'string' ? req.query.ordem : 'codigo_desc';
  const ordem =
    rawOrdem === 'nome' || rawOrdem === 'pedidos' || rawOrdem === 'valor'
      ? rawOrdem
      : 'codigo_desc';
  const editId = typeof req.query.editar === 'string' ? Number(req.query.editar) || 0 : 0;
  const editPatient = editId ? getPatient(editId) : null;
  const rawP = typeof req.query.p === 'string' ? Number(req.query.p) : 1;
  const pg = Number.isFinite(rawP) && rawP >= 1 ? Math.floor(rawP) : 1;
  const { rows, total, mais, summary } = listPatients(q, pg, 50, filtro, ordem);

  res.render('pacientes', {
    nav: 'pacientes',
    breadcrumb: 'Pacientes',
    pageTitle: 'Pacientes — Evolução Lab',
    notice: getNotice(req),
    q,
    filtro,
    ordem,
    pg,
    rows,
    total,
    mais,
    summary,
    editPatient,
  });
});

app.post('/pacientes/salvar', (req: Request, res: Response) => {
  savePatient(req.body?.id, String(req.body?.paciente ?? ''));
  res.redirect('/pacientes?ok=salvo');
});

app.post('/pacientes/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) deletePatient(id);
  res.redirect(appendOkParam(safeReferer(req, '/pacientes'), 'excluido'));
});

// ---------------------------------------------------------------------------
// Tabelas Técnicas
// ---------------------------------------------------------------------------
app.get('/tabelas', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim().toLowerCase() : '';
  const rawStatus = typeof req.query.status === 'string' ? req.query.status : 'todos';
  const status = rawStatus === 'ativos' || rawStatus === 'ocultos' ? rawStatus : 'todos';
  const rawSecao = typeof req.query.secao === 'string' ? req.query.secao : 'todas';
  const secao =
    rawSecao === 'cor' ||
    rawSecao === 'metal' ||
    rawSecao === 'forma' ||
    rawSecao === 'anta' ||
    rawSecao === 'cera'
      ? rawSecao
      : 'todas';

  const all = getLookups(true);
  const matchStatus = (ativo: boolean) =>
    status === 'todos' ? true : status === 'ativos' ? ativo : !ativo;

  const filteredColors = all.colors.filter(
    (c) => matchStatus(c.ativo) && (!q || c.cor.toLowerCase().includes(q) || String(c.id) === q)
  );
  const filteredMetals = all.metals.filter(
    (m) => matchStatus(m.ativo) && (!q || m.desc.toLowerCase().includes(q) || String(m.id) === q)
  );
  const filteredForms = all.paymentMethods.filter(
    (f) => matchStatus(f.ativo) && (!q || f.desc.toLowerCase().includes(q) || String(f.id) === q)
  );
  const filteredAntagonists = all.antagonists.filter(
    (a) => status !== 'ocultos' && (!q || a.anta.toLowerCase().includes(q) || String(a.id) === q)
  );
  const filteredWaxes = all.waxes.filter(
    (w) => status !== 'ocultos' && (!q || w.cera.toLowerCase().includes(q) || String(w.id) === q)
  );

  const tabSummary = {
    totalCores: all.colors.length,
    coresAtivas: all.colors.filter((c) => c.ativo).length,
    totalMetais: all.metals.length,
    metaisAtivos: all.metals.filter((m) => m.ativo).length,
    totalFormas: all.paymentMethods.length,
    formasAtivas: all.paymentMethods.filter((f) => f.ativo).length,
    totalAnta: all.antagonists.length,
    totalCera: all.waxes.length,
    totalOcultos:
      all.colors.filter((c) => !c.ativo).length +
      all.metals.filter((m) => !m.ativo).length +
      all.paymentMethods.filter((f) => !f.ativo).length,
  };

  res.render('tabelas', {
    nav: 'tabelas',
    breadcrumb: 'Tabelas Técnicas',
    pageTitle: 'Tabelas Técnicas — Evolução Lab',
    notice: getNotice(req),
    q,
    status,
    secao,
    tabSummary,
    lookups: {
      colors: filteredColors,
      metals: filteredMetals,
      paymentMethods: filteredForms,
      antagonists: filteredAntagonists,
      waxes: filteredWaxes,
    },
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
  res.redirect(appendOkParam(safeReferer(req, '/tabelas'), 'salvo'));
});

app.post('/tabelas/alternar', (req: Request, res: Response) => {
  const tipo = req.body?.tipo;
  const id = Number(req.body?.id || 0);
  if ((tipo === 'cor' || tipo === 'metal' || tipo === 'forma') && id > 0) {
    toggleLookupActive(tipo, id);
  }
  res.redirect(appendOkParam(safeReferer(req, '/tabelas'), 'alternado'));
});

// ---------------------------------------------------------------------------
// Financeiro (Contas a Receber + Livro Caixa)
// ---------------------------------------------------------------------------
app.get('/financeiro', (req: Request, res: Response) => {
  const tab = req.query.tab === 'caixa' ? 'caixa' : 'receber';
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const recFilter =
    req.query.f === 'abertos' || req.query.f === 'pagos' || req.query.f === 'vencidos'
      ? req.query.f
      : 'todos';
  const ccli = typeof req.query.ccli === 'string' ? Number(req.query.ccli) || 0 : 0;
  const cfor = typeof req.query.cfor === 'string' ? Number(req.query.cfor) || 0 : 0;
  const codFilter = Number(req.query.cod || 0) || 0;
  const de = typeof req.query.de === 'string' ? req.query.de.trim() : '';
  const ate = typeof req.query.ate === 'string' ? req.query.ate.trim() : '';
  const rawOrdem = typeof req.query.ordem === 'string' ? req.query.ordem : 'recentes';
  const recOrdem =
    rawOrdem === 'vencimento' || rawOrdem === 'maior_valor' ? rawOrdem : 'recentes';
  const ledOrdem =
    rawOrdem === 'data' || rawOrdem === 'maior_valor' ? rawOrdem : 'recentes';

  const editRecId = typeof req.query.editar_rec === 'string' ? Number(req.query.editar_rec) || 0 : 0;
  const editCaixaId = typeof req.query.editar_caixa === 'string' ? Number(req.query.editar_caixa) || 0 : 0;
  const hoje = new Date().toISOString().slice(0, 10);
  const lookups = getLookups(false);

  const receivables = listReceivables({
    status: recFilter,
    ccli: tab === 'receber' ? ccli : 0,
    cfor: tab === 'receber' ? cfor : 0,
    de: tab === 'receber' ? de : '',
    ate: tab === 'receber' ? ate : '',
    ordem: recOrdem,
    q: tab === 'receber' ? q : '',
    hoje,
  });

  let totalAberto = 0;
  let countAberto = 0;
  let totalPago = 0;
  let countPago = 0;
  let totalVencido = 0;
  let countVencido = 0;

  for (const r of receivables) {
    const val = parseValor(r.valorl || r.valorv);
    if (r.datapg) {
      totalPago += val;
      countPago++;
    } else {
      totalAberto += val;
      countAberto++;
      if (r.venc && r.venc < hoje) {
        totalVencido += val;
        countVencido++;
      }
    }
  }

  const ledgerData = listLedger(
    tab === 'caixa' ? codFilter : 0,
    tab === 'caixa' ? q : '',
    tab === 'caixa' ? de : '',
    tab === 'caixa' ? ate : '',
    ledOrdem
  );

  res.render('financeiro', {
    nav: 'financeiro',
    breadcrumb: tab === 'caixa' ? 'Financeiro / Livro Caixa' : 'Financeiro / Contas a Receber',
    pageTitle: 'Financeiro e Livro Caixa — Evolução Lab',
    notice: getNotice(req),
    tab,
    q,
    recFilter,
    ccli,
    cfor,
    codFilter,
    de,
    ate,
    ordem: rawOrdem,
    hoje,
    receivables,
    recTotals: {
      totalGeral: totalAberto + totalPago,
      totalAberto,
      countAberto,
      totalPago,
      countPago,
      totalVencido,
      countVencido,
    },
    editReceivable: editRecId ? getReceivable(editRecId) : null,
    editLedger: editCaixaId ? getLedgerEntry(editCaixaId) : null,
    ledger: ledgerData,
    dentistas: lookups.dentists,
    formas: lookups.paymentMethods,
  });
});

app.post('/financeiro/receber/salvar', (req: Request, res: Response) => {
  saveReceivable(req.body ?? {});
  res.redirect('/financeiro?tab=receber&ok=salvo');
});

app.post('/financeiro/receber/:id/baixar', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) markReceivablePaid(id);
  res.redirect(appendOkParam(safeReferer(req, '/financeiro?tab=receber'), 'baixado'));
});

app.post('/financeiro/receber/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) deleteReceivable(id);
  res.redirect(appendOkParam(safeReferer(req, '/financeiro?tab=receber'), 'excluido'));
});

app.post('/financeiro/caixa/salvar', (req: Request, res: Response) => {
  saveLedgerEntry(req.body ?? {});
  res.redirect('/financeiro?tab=caixa&ok=salvo');
});

app.post('/financeiro/caixa/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) deleteLedgerEntry(id);
  res.redirect(appendOkParam(safeReferer(req, '/financeiro?tab=caixa'), 'excluido'));
});

// ---------------------------------------------------------------------------
// Agenda, Telefones e Queima de Cerâmica
// ---------------------------------------------------------------------------
app.get('/agenda', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const cid = typeof req.query.cid === 'string' ? req.query.cid.trim() : '';
  const onlyCel = req.query.cel === '1';
  const cdent = typeof req.query.dentista === 'string' ? Number(req.query.dentista) || 0 : 0;
  const ccor = typeof req.query.cor === 'string' ? Number(req.query.cor) || 0 : 0;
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

  const agendaList = listAgenda(
    tab === 'agenda' ? q : '',
    tab === 'agenda' ? de : '',
    tab === 'agenda' ? ate : ''
  );
  const contactsList = listContacts(
    tab === 'telefones' ? q : '',
    tab === 'telefones' ? cid : '',
    tab === 'telefones' ? onlyCel : false
  );
  const ceramicsList = listCeramics(
    tab === 'ceramica' ? q : '',
    tab === 'ceramica' ? cdent : 0,
    tab === 'ceramica' ? ccor : 0
  );
  const contactCidades = getContactCities();

  const agendaSummary = {
    total: agendaList.length,
    hojeCount: agendaList.filter((a) => a.data === hoje).length,
    futurosCount: agendaList.filter((a) => Boolean(a.data && a.data >= hoje)).length,
  };
  const contactsSummary = {
    total: contactsList.length,
    cidadesCount: contactCidades.length,
    comCelularCount: contactsList.filter((c) => Boolean(c.fonece.trim())).length,
  };
  const ceramicsSummary = {
    total: ceramicsList.length,
    comPedidoCount: ceramicsList.filter((k) => k.reg > 0).length,
    comCorCount: ceramicsList.filter((k) => Boolean(k.cor)).length,
  };

  res.render('agenda', {
    nav: 'agenda',
    breadcrumb:
      tab === 'telefones'
        ? 'Agenda e Fones / Telefones'
        : tab === 'ceramica'
          ? 'Agenda e Fones / Queima de Cerâmica'
          : 'Agenda e Fones / Compromissos',
    pageTitle: 'Agenda, Telefones e Cerâmica — Evolução Lab',
    notice: getNotice(req),
    tab,
    q,
    cid,
    onlyCel,
    cdent,
    ccor,
    de,
    ate,
    hoje,
    agenda: agendaList,
    agendaSummary,
    editAgenda: editAgendaId ? getAgendaItem(editAgendaId) : null,
    contacts: contactsList,
    contactsSummary,
    contactCidades,
    editContact: editContactId ? getContact(editContactId) : null,
    ceramics: ceramicsList,
    ceramicsSummary,
    editCeramic: editCeramicId ? getCeramic(editCeramicId) : null,
    dentistas: lookups.dentists,
    cores: lookups.colors,
  });
});

app.post('/agenda/salvar', (req: Request, res: Response) => {
  saveAgendaItem(req.body ?? {});
  res.redirect('/agenda?tab=agenda&ok=salvo');
});

app.post('/agenda/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) deleteAgendaItem(id);
  res.redirect('/agenda?tab=agenda&ok=excluido');
});

app.post('/agenda/contato/salvar', (req: Request, res: Response) => {
  saveContact(req.body ?? {});
  res.redirect('/agenda?tab=telefones&ok=salvo');
});

app.post('/agenda/contato/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) deleteContact(id);
  res.redirect('/agenda?tab=telefones&ok=excluido');
});

app.post('/agenda/ceramica/salvar', (req: Request, res: Response) => {
  saveCeramic(req.body ?? {});
  res.redirect('/agenda?tab=ceramica&ok=salvo');
});

app.post('/agenda/ceramica/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) deleteCeramic(id);
  res.redirect('/agenda?tab=ceramica&ok=excluido');
});

app.get('/api/pacientes', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q : '';
  res.json({ r: searchPatients(q) });
});

app.post('/sair', (_req: Request, res: Response) => {
  res.render('sair', {
    nav: '',
    breadcrumb: 'Sessão Encerrada',
    pageTitle: 'Sessão encerrada — Evolução Lab',
  });
});

app.listen(PORT, '0.0.0.0', () => {
  console.log(`Evolução Lab listening on http://0.0.0.0:${PORT}`);
});
