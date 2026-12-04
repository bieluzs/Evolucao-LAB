import path from 'node:path';
import express, { Request, Response } from 'express';
import {
  addAgendaItem,
  addCeramic,
  addLedgerEntry,
  addLookupItem,
  deleteAgendaItem,
  getContact,
  getDashboardStats,
  getDentist,
  getDentistReport,
  getDentists,
  getLookups,
  getOrder,
  getPatient,
  listAgenda,
  listCeramics,
  listContacts,
  listDentistSummaries,
  listLedger,
  listOrders,
  listPatients,
  listReceivables,
  markReceivablePaid,
  parseValor,
  saveContact,
  saveDentist,
  saveOrder,
  savePatient,
  saveReceivable,
  searchPatients,
} from './src/store.js';

const PORT = Number(process.env.PORT) || 3000;
const app = express();

app.set('view engine', 'ejs');
app.set('views', path.resolve(process.cwd(), 'views'));
app.use(express.urlencoded({ extended: false }));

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
  const rawStatus = typeof req.query.status === 'string' ? req.query.status : 'todos';
  const status =
    rawStatus === 'pendentes' || rawStatus === 'entregues' ? rawStatus : 'todos';
  const rawP = typeof req.query.p === 'string' ? Number(req.query.p) : 1;
  const pg = Number.isFinite(rawP) && rawP >= 1 ? Math.floor(rawP) : 1;

  const { rows, total, mais } = listOrders({ q, cdent, status, page: pg, pageSize: 40 });
  const stats = getDashboardStats();

  res.render('lista', {
    nav: 'pedidos',
    breadcrumb: 'Livro de Registro',
    pageTitle: 'Livro de Registro — Evolução Prótese Dentária',
    r: rows,
    total,
    q,
    cdent,
    status,
    pg,
    mais,
    stats,
    dentistas: getDentists(),
  });
});

function renderOrderForm(res: Response, id?: number) {
  const o = id !== undefined ? getOrder(id) : null;
  if (id !== undefined && !o) {
    res.status(404).send('Registro não encontrado.');
    return;
  }
  const hoje = new Date().toISOString().slice(0, 10);
  const lookups = getLookups();
  res.render('form', {
    nav: o ? 'pedidos' : 'novo',
    breadcrumb: o ? `Livro de Registro / Registro #${o.id}` : 'Livro de Registro / Novo Pedido',
    pageTitle: o ? `Registro nº ${o.id} — Evolução` : 'Novo Pedido — Evolução',
    o,
    hoje,
    dentistas: lookups.dentists,
    cores: lookups.colors,
    antagonicos: lookups.antagonists,
    ceras: lookups.waxes,
    metais: lookups.metals,
  });
}

app.get('/pedido/novo', (_req: Request, res: Response) => {
  renderOrderForm(res);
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
  const formato = req.query.formato === 'a4' ? 'a4' : 'a5';
  const mostrarSpecs = req.query.specs === '1';
  res.render('nota', {
    o,
    debito,
    credito,
    formato,
    mostrarSpecs,
  });
});

app.get('/dentistas', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const editId = typeof req.query.editar === 'string' ? Number(req.query.editar) || 0 : 0;
  const editDentist = editId ? getDentist(editId) : null;
  res.render('dentistas', {
    nav: 'dentistas',
    breadcrumb: 'Dentistas e Clientes',
    pageTitle: 'Dentistas e Clientes — Evolução',
    q,
    dentistas: listDentistSummaries(q),
    editDentist,
  });
});

app.post('/dentistas/salvar', (req: Request, res: Response) => {
  saveDentist(req.body ?? {});
  res.redirect('/dentistas');
});

app.get('/dentistas/:id/relatorio', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  const report = getDentistReport(id);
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
  });
});

app.get('/pacientes', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const editId = typeof req.query.editar === 'string' ? Number(req.query.editar) || 0 : 0;
  const editPatient = editId ? getPatient(editId) : null;
  const rawP = typeof req.query.p === 'string' ? Number(req.query.p) : 1;
  const pg = Number.isFinite(rawP) && rawP >= 1 ? Math.floor(rawP) : 1;
  const { rows, total, mais } = listPatients(q, pg, 50);
  res.render('pacientes', {
    nav: 'pacientes',
    breadcrumb: 'Pacientes',
    pageTitle: 'Pacientes — Evolução',
    q,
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

app.get('/tabelas', (_req: Request, res: Response) => {
  const lookups = getLookups();
  res.render('tabelas', {
    nav: 'tabelas',
    breadcrumb: 'Tabelas Técnicas',
    pageTitle: 'Tabelas Técnicas — Evolução',
    lookups,
  });
});

app.post('/tabelas/adicionar', (req: Request, res: Response) => {
  const tipo = req.body?.tipo;
  const nome = String(req.body?.nome ?? '');
  if (tipo === 'cor' || tipo === 'metal' || tipo === 'forma') {
    addLookupItem(tipo, nome);
  }
  res.redirect('/tabelas');
});

app.get('/financeiro', (req: Request, res: Response) => {
  const tab = req.query.tab === 'caixa' ? 'caixa' : 'receber';
  const recFilter =
    req.query.f === 'abertos' || req.query.f === 'pagos' ? req.query.f : 'todos';
  const codFilter = Number(req.query.cod || 0) || 0;
  const hoje = new Date().toISOString().slice(0, 10);
  const lookups = getLookups();
  const ledgerData = listLedger(codFilter);

  res.render('financeiro', {
    nav: 'financeiro',
    breadcrumb: tab === 'caixa' ? 'Financeiro / Livro Caixa' : 'Financeiro / Contas a Receber',
    pageTitle: 'Financeiro & Livro Caixa — Evolução',
    tab,
    recFilter,
    codFilter,
    hoje,
    receivables: listReceivables(recFilter),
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
  if (Number.isInteger(id) && id > 0) {
    markReceivablePaid(id);
  }
  res.redirect('/financeiro?tab=receber');
});

app.post('/financeiro/caixa/salvar', (req: Request, res: Response) => {
  addLedgerEntry(req.body ?? {});
  res.redirect('/financeiro?tab=caixa');
});

app.get('/agenda', (req: Request, res: Response) => {
  const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
  const tab =
    req.query.tab === 'telefones' || req.query.tab === 'ceramica'
      ? req.query.tab
      : 'agenda';
  const editContactId = typeof req.query.editar === 'string' ? Number(req.query.editar) || 0 : 0;
  const editContact = editContactId ? getContact(editContactId) : null;
  const hoje = new Date().toISOString().slice(0, 10);
  const lookups = getLookups();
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
    hoje,
    agenda: listAgenda(),
    contacts: listContacts(q),
    editContact,
    ceramics: listCeramics(),
    dentistas: lookups.dentists,
    cores: lookups.colors,
  });
});

app.post('/agenda/salvar', (req: Request, res: Response) => {
  addAgendaItem(req.body ?? {});
  res.redirect('/agenda?tab=agenda');
});

app.post('/agenda/:id/excluir', (req: Request, res: Response) => {
  const id = Number(req.params.id);
  if (Number.isInteger(id) && id > 0) {
    deleteAgendaItem(id);
  }
  res.redirect('/agenda?tab=agenda');
});

app.post('/agenda/contato/salvar', (req: Request, res: Response) => {
  saveContact(req.body ?? {});
  res.redirect('/agenda?tab=telefones');
});

app.post('/agenda/ceramica/salvar', (req: Request, res: Response) => {
  addCeramic(req.body ?? {});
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
