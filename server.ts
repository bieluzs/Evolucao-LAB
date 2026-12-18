import path from 'node:path';
import express, { NextFunction, Request, Response } from 'express';
import {
  AgendaSortKey,
  CeramicSortKey,
  ContactSortKey,
  DentistReportSortKey,
  DentistSortKey,
  LedgerSortKey,
  OrderSortKey,
  PatientSortKey,
  ReceivableSortKey,
  ServiceSortKey,
  SortDir,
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
  getLabConfig,
  getLedgerEntry,
  getLookups,
  getNextOrderId,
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
  deleteLogo,
  getLogoBuffer,
  listServices,
  markOrderDelivered,
  markReceivablePaid,
  parseValor,
  saveAgendaItem,
  saveCeramic,
  saveContact,
  saveDentist,
  saveLabConfig,
  saveLogo,
  validateLogoPng,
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

const TRANSIENT_PARAMS = new Set([
  'ok',
  'editar',
  'editar_rec',
  'editar_caixa',
  'editar_agenda',
  'editar_ceramica',
  'editar_lab',
  'editar_logo',
]);

function withQuery(
  basePath: string,
  baseQuery: Record<string, unknown> | undefined,
  overrides: Record<string, string | number | boolean | null | undefined> = {},
  removeKeys: string[] = []
): string {
  const params = new URLSearchParams();
  const removeSet = new Set(removeKeys);
  const resetPage = !Object.prototype.hasOwnProperty.call(overrides, 'p');

  if (baseQuery) {
    for (const [k, raw] of Object.entries(baseQuery)) {
      if (TRANSIENT_PARAMS.has(k) || removeSet.has(k)) continue;
      if (resetPage && k === 'p') continue;
      if (typeof raw === 'string' && raw !== '') {
        params.set(k, raw);
      }
    }
  }

  if (
    Object.prototype.hasOwnProperty.call(overrides, 'sort') ||
    Object.prototype.hasOwnProperty.call(overrides, 'dir')
  ) {
    params.delete('ordem');
  }

  for (const [k, raw] of Object.entries(overrides)) {
    if (raw === null || raw === undefined || raw === '' || raw === false) {
      params.delete(k);
    } else if (raw === true) {
      params.set(k, '1');
    } else {
      params.set(k, String(raw));
    }
  }

  const qs = params.toString();
  return qs ? `${basePath}?${qs}` : basePath;
}

function sortUrl(
  basePath: string,
  baseQuery: Record<string, unknown> | undefined,
  col: string,
  activeSort: string,
  activeDir: SortDir,
  defaultDir: SortDir = 'asc'
): string {
  const nextDir: SortDir = activeSort === col ? (activeDir === 'asc' ? 'desc' : 'asc') : defaultDir;
  return withQuery(basePath, baseQuery, { sort: col, dir: nextDir });
}

function ariaSort(col: string, activeSort: string, activeDir: SortDir): string {
  if (col !== activeSort) return 'none';
  return activeDir === 'asc' ? 'ascending' : 'descending';
}

function sortGlyph(col: string, activeSort: string, activeDir: SortDir): string {
  if (col !== activeSort) return '↕';
  return activeDir === 'asc' ? '↑' : '↓';
}

function resolveSort<T extends string>(
  rawSort: unknown,
  rawDir: unknown,
  allowed: readonly T[],
  defaultSort: T,
  defaultDir: SortDir,
  legacyMap?: Record<string, { sort: T; dir: SortDir }>,
  rawLegacy?: unknown
): { sort: T; dir: SortDir } {
  const s = typeof rawSort === 'string' ? rawSort : '';
  const d = typeof rawDir === 'string' ? rawDir : '';
  if ((allowed as readonly string[]).includes(s)) {
    return {
      sort: s as T,
      dir: d === 'asc' || d === 'desc' ? d : defaultDir,
    };
  }
  const leg = typeof rawLegacy === 'string' ? rawLegacy : '';
  if (legacyMap && leg && legacyMap[leg]) {
    return legacyMap[leg];
  }
  return {
    sort: defaultSort,
    dir: d === 'asc' || d === 'desc' ? d : defaultDir,
  };
}

app.locals.br = br;
app.locals.money = money;
app.locals.parseValor = parseValor;
app.locals.formatHora = formatHora;
app.locals.withQuery = withQuery;
app.locals.sortUrl = sortUrl;
app.locals.ariaSort = ariaSort;
app.locals.sortGlyph = sortGlyph;

app.use((req: Request, res: Response, next: NextFunction) => {
  res.locals.currentQuery = req.query as Record<string, unknown>;
  res.locals.lab = getLabConfig();
  next();
});

// ---------------------------------------------------------------------------
// Livro de Registro (Pedidos)
// ---------------------------------------------------------------------------
const ORDER_SORT_KEYS: readonly OrderSortKey[] = [
  'id',
  'datae',
  'dentista',
  'paciente',
  'servico',
  'datas',
  'valor',
  'obs',
];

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

  const { sort, dir } = resolveSort<OrderSortKey>(
    req.query.sort,
    req.query.dir,
    ORDER_SORT_KEYS,
    'id',
    'desc',
    {
      recentes: { sort: 'id', dir: 'desc' },
      antigos: { sort: 'id', dir: 'asc' },
      maior_valor: { sort: 'valor', dir: 'desc' },
      menor_valor: { sort: 'valor', dir: 'asc' },
    },
    req.query.ordem
  );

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
    sort,
    dir,
    page: pg,
    pageSize: 40,
  });
  const stats = getDashboardStats();
  const lookups = getLookups(true);
  const activeLookups = getLookups(false);
  const filterPatient = cpac ? getPatient(cpac) : null;
  const filterDentist = cdent ? getDentist(cdent) : null;
  const filterColor = scor ? lookups.colors.find((c) => c.id === scor) ?? null : null;
  const filterMetal = cmetal ? lookups.metals.find((m) => m.id === cmetal) ?? null : null;

  res.render('lista', {
    nav: 'pedidos',
    breadcrumb: 'Livro de Registro',
    pageTitle: 'Livro de Registro — Evolução Lab',
    notice: getNotice(req),
    r: result.rows,
    total: result.total,
    totalPages: Math.ceil(result.total / 40),
    totalValorFiltrado: result.totalValorFiltrado,
    q,
    cdent,
    cpac,
    filterPatient,
    filterDentist,
    filterColor,
    filterMetal,
    scor,
    cmetal,
    de,
    ate,
    status,
    sort,
    dir,
    pg,
    mais: result.mais,
    stats,
    dentistas: activeLookups.dentists,
    cores: activeLookups.colors,
    metais: activeLookups.metals,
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

  const nextOrderId = getNextOrderId();

  res.render('form', {
    nav: o ? 'pedidos' : 'novo',
    breadcrumb: o ? `Livro de Registro / Registro #${o.id}` : `Livro de Registro / Novo Pedido #${nextOrderId}`,
    pageTitle: o ? `Registro nº ${o.id} — Evolução Lab` : `Novo Pedido nº ${nextOrderId} — Evolução Lab`,
    notice: '',
    o,
    nextOrderId,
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
const SERVICE_SORT_KEYS: readonly ServiceSortKey[] = ['id', 'desc1', 'desc2', 'usos', 'valor'];

app.get('/servicos', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const rawFiltro = typeof req.query.f === 'string' ? req.query.f : 'todos';
  const filtro = rawFiltro === 'usados' || rawFiltro === 'sem_uso' ? rawFiltro : 'todos';
  const { sort, dir } = resolveSort<ServiceSortKey>(
    req.query.sort,
    req.query.dir,
    SERVICE_SORT_KEYS,
    'id',
    'desc',
    {
      codigo_desc: { sort: 'id', dir: 'desc' },
      usos: { sort: 'usos', dir: 'desc' },
      valor: { sort: 'valor', dir: 'desc' },
      nome: { sort: 'desc1', dir: 'asc' },
    },
    req.query.ordem
  );

  const editId = typeof req.query.editar === 'string' ? Number(req.query.editar) || 0 : 0;
  const editService = editId ? getService(editId) : null;
  const rawP = typeof req.query.p === 'string' ? Number(req.query.p) : 1;
  const pg = Number.isFinite(rawP) && rawP >= 1 ? Math.floor(rawP) : 1;
  const { rows, total, mais, summary } = listServices(q, pg, 50, filtro, sort, dir);

  res.render('servicos', {
    nav: 'servicos',
    breadcrumb: 'Peças e Serviços',
    pageTitle: 'Peças e Serviços — Evolução Lab',
    notice: getNotice(req),
    q,
    filtro,
    sort,
    dir,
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
const DENTIST_SORT_KEYS: readonly DentistSortKey[] = [
  'id',
  'nome',
  'cidade',
  'pedidos',
  'pendentes',
  'ultimo',
  'faturamento',
];

app.get('/dentistas', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const cid = typeof req.query.cid === 'string' ? req.query.cid.trim() : '';
  const rawStatus = typeof req.query.status === 'string' ? req.query.status : '';
  const status: 'todos' | 'pendentes' | 'sem_pendentes' =
    rawStatus === 'pendentes' || rawStatus === 'sem_pendentes'
      ? rawStatus
      : req.query.pendentes === '1'
        ? 'pendentes'
        : 'todos';

  const { sort, dir } = resolveSort<DentistSortKey>(
    req.query.sort,
    req.query.dir,
    DENTIST_SORT_KEYS,
    'nome',
    'asc',
    {
      nome: { sort: 'nome', dir: 'asc' },
      codigo: { sort: 'id', dir: 'asc' },
      pedidos: { sort: 'pedidos', dir: 'desc' },
      faturamento: { sort: 'faturamento', dir: 'desc' },
    },
    req.query.ordem
  );

  const editId = typeof req.query.editar === 'string' ? Number(req.query.editar) || 0 : 0;
  const editDentist = editId ? getDentist(editId) : null;

  const { rows, cidades, summary } = listDentistSummaries({ q, cid, status, sort, dir });
  res.render('dentistas', {
    nav: 'dentistas',
    breadcrumb: 'Dentistas e Clientes',
    pageTitle: 'Dentistas e Clientes — Evolução Lab',
    notice: getNotice(req),
    q,
    cid,
    status,
    sort,
    dir,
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

const DENTIST_REPORT_SORT_KEYS: readonly DentistReportSortKey[] = [
  'id',
  'datae',
  'paciente',
  'servico',
  'datas',
  'valor',
  'obs',
];

app.get('/dentistas/:id/relatorio', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  const de = typeof req.query.de === 'string' ? req.query.de.trim() : '';
  const ate = typeof req.query.ate === 'string' ? req.query.ate.trim() : '';
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const rawStatus = typeof req.query.status === 'string' ? req.query.status : 'todos';
  const status = rawStatus === 'pendentes' || rawStatus === 'entregues' ? rawStatus : 'todos';
  const { sort, dir } = resolveSort<DentistReportSortKey>(
    req.query.sort,
    req.query.dir,
    DENTIST_REPORT_SORT_KEYS,
    'id',
    'desc'
  );

  const report = getDentistReport(id, de, ate, q, status, sort, dir);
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
    sort,
    dir,
  });
});

// ---------------------------------------------------------------------------
// Pacientes
// ---------------------------------------------------------------------------
const PATIENT_SORT_KEYS: readonly PatientSortKey[] = ['id', 'paciente', 'pedidos', 'valor', 'ultimo'];

app.get('/pacientes', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const rawFiltro = typeof req.query.f === 'string' ? req.query.f : 'todos';
  const filtro =
    rawFiltro === 'com_pedidos' || rawFiltro === 'sem_pedidos' ? rawFiltro : 'todos';
  const { sort, dir } = resolveSort<PatientSortKey>(
    req.query.sort,
    req.query.dir,
    PATIENT_SORT_KEYS,
    'id',
    'desc',
    {
      codigo_desc: { sort: 'id', dir: 'desc' },
      nome: { sort: 'paciente', dir: 'asc' },
      pedidos: { sort: 'pedidos', dir: 'desc' },
      valor: { sort: 'valor', dir: 'desc' },
    },
    req.query.ordem
  );

  const editId = typeof req.query.editar === 'string' ? Number(req.query.editar) || 0 : 0;
  const editPatient = editId ? getPatient(editId) : null;
  const rawP = typeof req.query.p === 'string' ? Number(req.query.p) : 1;
  const pg = Number.isFinite(rawP) && rawP >= 1 ? Math.floor(rawP) : 1;
  const { rows, total, mais, summary } = listPatients(q, pg, 50, filtro, sort, dir);

  res.render('pacientes', {
    nav: 'pacientes',
    breadcrumb: 'Pacientes',
    pageTitle: 'Pacientes — Evolução Lab',
    notice: getNotice(req),
    q,
    filtro,
    sort,
    dir,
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
type LookupSortKey = 'id' | 'nome' | 'ativo';
const LOOKUP_SORT_KEYS: readonly LookupSortKey[] = ['id', 'nome', 'ativo'];

app.get('/tabelas', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const qLower = q.toLowerCase();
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

  const { sort, dir } = resolveSort<LookupSortKey>(
    req.query.sort,
    req.query.dir,
    LOOKUP_SORT_KEYS,
    'id',
    'asc'
  );

  const all = getLookups(true);
  const matchStatus = (ativo: boolean) =>
    status === 'todos' ? true : status === 'ativos' ? ativo : !ativo;

  const cmpLookups = <T extends { id: number }>(
    a: T,
    b: T,
    getNome: (x: T) => string,
    getAtivo: (x: T) => boolean
  ) => {
    let r = 0;
    if (sort === 'nome') {
      r = getNome(a).localeCompare(getNome(b), 'pt-BR', { numeric: true, sensitivity: 'base' });
    } else if (sort === 'ativo') {
      r = (getAtivo(b) ? 1 : 0) - (getAtivo(a) ? 1 : 0);
    } else {
      r = a.id - b.id;
    }
    if (dir === 'desc') r = -r;
    return r || a.id - b.id;
  };

  const filteredColors = all.colors
    .filter((c) => matchStatus(c.ativo) && (!qLower || c.cor.toLowerCase().includes(qLower) || String(c.id) === qLower))
    .sort((a, b) => cmpLookups(a, b, (x) => x.cor, (x) => x.ativo));

  const filteredMetals = all.metals
    .filter((m) => matchStatus(m.ativo) && (!qLower || m.desc.toLowerCase().includes(qLower) || String(m.id) === qLower))
    .sort((a, b) => cmpLookups(a, b, (x) => x.desc, (x) => x.ativo));

  const filteredForms = all.paymentMethods
    .filter((f) => matchStatus(f.ativo) && (!qLower || f.desc.toLowerCase().includes(qLower) || String(f.id) === qLower))
    .sort((a, b) => cmpLookups(a, b, (x) => x.desc, (x) => x.ativo));

  const filteredAntagonists = all.antagonists
    .filter((a) => status !== 'ocultos' && (!qLower || a.anta.toLowerCase().includes(qLower) || String(a.id) === qLower))
    .sort((a, b) => cmpLookups(a, b, (x) => x.anta, () => true));

  const filteredWaxes = all.waxes
    .filter((w) => status !== 'ocultos' && (!qLower || w.cera.toLowerCase().includes(qLower) || String(w.id) === qLower))
    .sort((a, b) => cmpLookups(a, b, (x) => x.cera, () => true));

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
    sort,
    dir,
    editarLab: req.query.editar_lab === '1',
    editarLogo: req.query.editar_logo === '1',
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

app.post('/lab/salvar', (req: Request, res: Response) => {
  saveLabConfig({
    nome: String(req.body?.nome ?? ''),
    endereco: String(req.body?.endereco ?? ''),
    cidadeUf: String(req.body?.cidadeUf ?? ''),
    telefone: String(req.body?.telefone ?? ''),
  });
  const ref = safeReferer(req, '/tabelas');
  const url = new URL(ref, 'http://localhost');
  url.searchParams.delete('editar_lab');
  url.searchParams.set('ok', 'salvo');
  res.redirect(url.pathname + url.search);
});

app.get('/lab/logo', (_req: Request, res: Response) => {
  const png = getLogoBuffer();
  if (!png) {
    res.status(404).end();
    return;
  }
  // a URL leva ?v=<versao>; ao trocar o logo a URL muda, entao pode ficar em cache
  res.setHeader('Cache-Control', 'public, max-age=31536000, immutable');
  res.type('image/png').send(png);
});

app.post('/lab/logo', express.raw({ type: 'image/png', limit: '3mb' }), (req: Request, res: Response) => {
  const buf = Buffer.isBuffer(req.body) ? req.body : Buffer.alloc(0);
  const erro = validateLogoPng(buf);
  if (erro) {
    res.status(400).json({ ok: false, erro });
    return;
  }
  saveLogo(buf);
  res.json({ ok: true });
});

app.post('/lab/logo/remover', (_req: Request, res: Response) => {
  deleteLogo();
  res.redirect('/tabelas');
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
const RECEIVABLE_SORT_KEYS: readonly ReceivableSortKey[] = [
  'id',
  'venc',
  'cliente',
  'forma',
  'ref',
  'valor',
  'status',
];
const LEDGER_SORT_KEYS: readonly LedgerSortKey[] = ['id', 'data', 'cod', 'desc1', 'valor'];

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

  const recSort = resolveSort<ReceivableSortKey>(
    req.query.sort,
    req.query.dir,
    RECEIVABLE_SORT_KEYS,
    'id',
    'desc',
    {
      recentes: { sort: 'id', dir: 'desc' },
      vencimento: { sort: 'venc', dir: 'asc' },
      maior_valor: { sort: 'valor', dir: 'desc' },
    },
    req.query.ordem
  );

  const ledSort = resolveSort<LedgerSortKey>(
    req.query.sort,
    req.query.dir,
    LEDGER_SORT_KEYS,
    'id',
    'desc',
    {
      recentes: { sort: 'id', dir: 'desc' },
      data: { sort: 'data', dir: 'desc' },
      maior_valor: { sort: 'valor', dir: 'desc' },
    },
    req.query.ordem
  );

  const editRecId = typeof req.query.editar_rec === 'string' ? Number(req.query.editar_rec) || 0 : 0;
  const editCaixaId = typeof req.query.editar_caixa === 'string' ? Number(req.query.editar_caixa) || 0 : 0;
  const hoje = new Date().toISOString().slice(0, 10);
  const lookups = getLookups(false);
  const allDentists = lookups.dentists;
  const filterCliDentist = ccli ? getDentist(ccli) : null;
  const filterForma = cfor ? getLookups(true).paymentMethods.find((f) => f.id === cfor) ?? null : null;

  const receivables = listReceivables({
    status: recFilter,
    ccli: tab === 'receber' ? ccli : 0,
    cfor: tab === 'receber' ? cfor : 0,
    de: tab === 'receber' ? de : '',
    ate: tab === 'receber' ? ate : '',
    sort: recSort.sort,
    dir: recSort.dir,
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
    ledSort.sort,
    ledSort.dir
  );

  const activeSort = tab === 'caixa' ? ledSort.sort : recSort.sort;
  const activeDir = tab === 'caixa' ? ledSort.dir : recSort.dir;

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
    filterCliDentist,
    filterForma,
    codFilter,
    de,
    ate,
    sort: activeSort,
    dir: activeDir,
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
    dentistas: allDentists,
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
const AGENDA_SORT_KEYS: readonly AgendaSortKey[] = ['id', 'data', 'hora', 'desc1'];
const CONTACT_SORT_KEYS: readonly ContactSortKey[] = ['nome', 'cid', 'obs'];
const CERAMIC_SORT_KEYS: readonly CeramicSortKey[] = ['id', 'reg', 'dentista', 'paciente', 'cor', 'desc1'];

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

  const agSort = resolveSort<AgendaSortKey>(req.query.sort, req.query.dir, AGENDA_SORT_KEYS, 'id', 'desc');
  const conSort = resolveSort<ContactSortKey>(req.query.sort, req.query.dir, CONTACT_SORT_KEYS, 'nome', 'asc');
  const cerSort = resolveSort<CeramicSortKey>(req.query.sort, req.query.dir, CERAMIC_SORT_KEYS, 'id', 'desc');

  const editAgendaId = typeof req.query.editar_agenda === 'string' ? Number(req.query.editar_agenda) || 0 : 0;
  const editContactId = typeof req.query.editar === 'string' ? Number(req.query.editar) || 0 : 0;
  const editCeramicId = typeof req.query.editar_ceramica === 'string' ? Number(req.query.editar_ceramica) || 0 : 0;

  const hoje = new Date().toISOString().slice(0, 10);
  const lookups = getLookups(false);
  const filterDentist = cdent ? getDentist(cdent) : null;
  const filterColor = ccor ? getLookups(true).colors.find((c) => c.id === ccor) ?? null : null;

  const agendaList = listAgenda(
    tab === 'agenda' ? q : '',
    tab === 'agenda' ? de : '',
    tab === 'agenda' ? ate : '',
    agSort.sort,
    agSort.dir
  );
  const contactsList = listContacts(
    tab === 'telefones' ? q : '',
    tab === 'telefones' ? cid : '',
    tab === 'telefones' ? onlyCel : false,
    conSort.sort,
    conSort.dir
  );
  const ceramicsList = listCeramics(
    tab === 'ceramica' ? q : '',
    tab === 'ceramica' ? cdent : 0,
    tab === 'ceramica' ? ccor : 0,
    cerSort.sort,
    cerSort.dir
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

  const activeSort = tab === 'telefones' ? conSort.sort : tab === 'ceramica' ? cerSort.sort : agSort.sort;
  const activeDir = tab === 'telefones' ? conSort.dir : tab === 'ceramica' ? cerSort.dir : agSort.dir;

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
    filterDentist,
    filterColor,
    de,
    ate,
    sort: activeSort,
    dir: activeDir,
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

app.all('/api/heartbeat', (_req: Request, res: Response) => {
  res.json({ ok: true });
});

app.post('/api/janela-fechada', (_req: Request, res: Response) => {
  res.status(204).end();
});

app.post('/sair', (_req: Request, res: Response) => {
  res.redirect('/');
});

app.listen(PORT, '0.0.0.0', () => {
  console.log(`Evolução Lab listening on http://0.0.0.0:${PORT}`);
});
