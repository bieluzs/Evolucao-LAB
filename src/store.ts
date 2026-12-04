import fs from 'node:fs';
import path from 'node:path';

/**
 * Evolucao Lab - Camada de Dados em Memoria com Persistencia Local
 * ----------------------------------------------------------------
 * Carrega os dados iniciais de `data/seed.json` (extraido do sistema DOS)
 * e grava todas as alteracoes feitas durante o uso em `data/runtime_changes.json`
 * para que nada se perca ao reiniciar o servidor.
 */

export interface Dentist {
  id: number;
  nome: string;
  end: string;
  bairro: string;
  cep1: string;
  cep2: string;
  cid: string;
  uf: string;
  fone: string;
  coml: string;
  endcob: string;
  data1: string;
  data2: string;
}

export interface DentistSummary extends Dentist {
  totalPedidos: number;
  ultimoPedido: string | null;
  totalValor: number;
}

export interface Patient {
  id: number;
  paciente: string;
}

export interface PatientSummary extends Patient {
  totalPedidos: number;
  ultimoPedido: string | null;
}

export interface OrderService {
  id: number;
  desc1: string;
  desc2: string;
}

export interface Color {
  id: number;
  cor: string;
}

export interface Antagonist {
  id: number;
  anta: string;
}

export interface Wax {
  id: number;
  cera: string;
}

export interface Metal {
  id: number;
  desc: string;
}

export interface OrderRecord {
  id: number;
  datae: string | null;
  cdent: number;
  cpac: number;
  codser: number;
  scor: number;
  canta: number;
  ccera: number;
  cmetal: number;
  datas: string | null;
  valor: string;
  obs: string;
}

export interface OrderView {
  id: number;
  datae: string | null;
  cdent: number;
  dentista: string;
  cpac: number;
  paciente: string;
  codser: number;
  desc1: string;
  desc2: string;
  servico: string;
  scor: number;
  cor: string;
  canta: number;
  antagonico: string;
  ccera: number;
  cera: string;
  cmetal: number;
  metal: string;
  datas: string | null;
  valor: string;
  obs: string;
  pendente: boolean;
}

export interface Receivable {
  id: number;
  data: string | null;
  ccli: number;
  cliente: string;
  cfor: number;
  forma: string;
  venc: string | null;
  valorv: string;
  valorj: string;
  valort: string;
  valord: string;
  valorl: string;
  datapg: string | null;
  ref: string;
}

export interface PaymentMethod {
  id: number;
  desc: string;
}

export interface LedgerEntry {
  id: number;
  data: string | null;
  desc1: string;
  desc2: string;
  valor: number;
  cod: number; // 1 = Entrada, 2 = Saida
}

export interface AgendaItem {
  id: number;
  data: string | null;
  hora: number;
  desc1: string;
  desc2: string;
  desc3: string;
}

export interface Contact {
  id: number;
  nome: string;
  end: string;
  bairro: string;
  cep1: string;
  cep2: string;
  cid: string;
  uf: string;
  foner: string;
  fonec: string;
  fonece: string;
  fonerc: string;
  obs: string;
}

export interface CeramicFiring {
  id: number;
  reg: number;
  cdent: number;
  dentista: string;
  cpac: number;
  paciente: string;
  ccor: number;
  cor: string;
  desc1: string;
  desc2: string;
  desc3: string;
  desc4: string;
}

interface StoredReceivable {
  id: number;
  data: string | null;
  ccli: number;
  cfor: number;
  venc: string | null;
  valorv: string;
  valorj: string;
  valort: string;
  valord: string;
  valorl: string;
  datapg: string | null;
  ref: string;
}

interface StoredCeramic {
  id: number;
  reg: number;
  cdent: number;
  cpac: number;
  ccor: number;
  desc1: string;
  desc2: string;
  desc3: string;
  desc4: string;
}

interface RawSeed {
  dentists: Partial<Dentist>[];
  patients: { id: number; paciente: string }[];
  order_services: { id: number; desc1: string; desc2: string }[];
  colors: { id: number; cor: string }[];
  antagonists: { id: number; anta: string }[];
  waxes: { id: number; cera: string }[];
  metals: { id: number; desc: string }[];
  orders: {
    id: number;
    datae: string | null;
    cdent: number;
    cpac: number;
    codser?: number;
    scor?: number;
    canta?: number;
    ccera?: number;
    cmetal?: number;
    datas: string | null;
    valor: string;
    obs: string;
  }[];
  receivables: StoredReceivable[];
  e10_misc: { id: number; desc: string }[];
  ledger: LedgerEntry[];
  agenda: AgendaItem[];
  contacts: Partial<Contact>[];
  e23_misc: StoredCeramic[];
}

interface RuntimeChanges {
  dentists?: Record<string, Dentist>;
  patients?: Record<string, string>;
  services?: Record<string, OrderService>;
  orders?: Record<string, OrderRecord>;
  colors?: Color[];
  metals?: Metal[];
  paymentMethods?: PaymentMethod[];
  receivables?: Record<string, StoredReceivable>;
  ledger?: Record<string, LedgerEntry>;
  agenda?: Record<string, AgendaItem>;
  contacts?: Record<string, Contact>;
  ceramics?: Record<string, StoredCeramic>;
}

const dataDir = path.resolve(process.cwd(), 'data');
const seedPath = path.join(dataDir, 'seed.json');
const runtimePath = path.join(dataDir, 'runtime_changes.json');

const rawSeed = JSON.parse(fs.readFileSync(seedPath, 'utf-8')) as RawSeed;
let runtimeChanges: RuntimeChanges = {};
if (fs.existsSync(runtimePath)) {
  try {
    runtimeChanges = JSON.parse(fs.readFileSync(runtimePath, 'utf-8')) as RuntimeChanges;
  } catch {
    runtimeChanges = {};
  }
}

function flushChanges(): void {
  try {
    fs.writeFileSync(runtimePath, JSON.stringify(runtimeChanges), 'utf-8');
  } catch (err) {
    console.error('Aviso: falha ao gravar runtime_changes.json:', err);
  }
}

const dentistById = new Map<number, Dentist>();
let maxDentistId = 0;
for (const d of rawSeed.dentists ?? []) {
  const id = Number(d.id ?? 0);
  if (!id) continue;
  dentistById.set(id, {
    id,
    nome: d.nome ?? '',
    end: d.end ?? '',
    bairro: d.bairro ?? '',
    cep1: d.cep1 ?? '',
    cep2: d.cep2 ?? '',
    cid: d.cid ?? '',
    uf: d.uf ?? '',
    fone: d.fone ?? '',
    coml: d.coml ?? '',
    endcob: d.endcob ?? '',
    data1: d.data1 ?? '',
    data2: d.data2 ?? '',
  });
  if (id > maxDentistId) maxDentistId = id;
}
for (const d of Object.values(runtimeChanges.dentists ?? {})) {
  dentistById.set(d.id, d);
  if (d.id > maxDentistId) maxDentistId = d.id;
}

const patientById = new Map<number, string>();
const patientIdByName = new Map<string, number>();
let maxPatientId = 0;
for (const p of rawSeed.patients ?? []) {
  const id = Number(p.id);
  const nome = (p.paciente ?? '').trim();
  patientById.set(id, nome);
  if (nome && !patientIdByName.has(nome.toUpperCase())) {
    patientIdByName.set(nome.toUpperCase(), id);
  }
  if (id > maxPatientId) maxPatientId = id;
}
for (const [k, nome] of Object.entries(runtimeChanges.patients ?? {})) {
  const id = Number(k);
  patientById.set(id, nome);
  if (nome) patientIdByName.set(nome.toUpperCase(), id);
  if (id > maxPatientId) maxPatientId = id;
}

const servicesById = new Map<number, OrderService>();
for (const s of rawSeed.order_services ?? []) {
  servicesById.set(Number(s.id), {
    id: Number(s.id),
    desc1: s.desc1 ?? '',
    desc2: s.desc2 ?? '',
  });
}
for (const s of Object.values(runtimeChanges.services ?? {})) {
  servicesById.set(s.id, s);
}

const colorsList: Color[] = (rawSeed.colors ?? []).map((c) => ({
  id: Number(c.id),
  cor: c.cor ?? '',
}));
for (const c of runtimeChanges.colors ?? []) {
  if (!colorsList.some((x) => x.id === c.id)) colorsList.push(c);
}
const colorById = new Map<number, string>(colorsList.map((c) => [c.id, c.cor]));

const antagonistsList: Antagonist[] = (rawSeed.antagonists ?? []).map((a) => ({
  id: Number(a.id),
  anta: a.anta ?? '',
}));
const antagonistById = new Map<number, string>(antagonistsList.map((a) => [a.id, a.anta]));

const waxesList: Wax[] = (rawSeed.waxes ?? []).map((w) => ({
  id: Number(w.id),
  cera: w.cera ?? '',
}));
const waxById = new Map<number, string>(waxesList.map((w) => [w.id, w.cera]));

const metalsList: Metal[] = (rawSeed.metals ?? []).map((m) => ({
  id: Number(m.id),
  desc: m.desc ?? '',
}));
for (const m of runtimeChanges.metals ?? []) {
  if (!metalsList.some((x) => x.id === m.id)) metalsList.push(m);
}
const metalById = new Map<number, string>(metalsList.map((m) => [m.id, m.desc]));

const paymentMethodsList: PaymentMethod[] = (rawSeed.e10_misc ?? []).map((m) => ({
  id: Number(m.id),
  desc: m.desc ?? '',
}));
for (const pm of runtimeChanges.paymentMethods ?? []) {
  if (!paymentMethodsList.some((x) => x.id === pm.id)) paymentMethodsList.push(pm);
}
const paymentMethodById = new Map<number, string>(
  paymentMethodsList.map((m) => [m.id, m.desc])
);

const ordersById = new Map<number, OrderRecord>();
let maxOrderId = 0;
for (const o of rawSeed.orders ?? []) {
  const id = Number(o.id);
  const rec: OrderRecord = {
    id,
    datae: o.datae || null,
    cdent: Math.round(Number(o.cdent || 0)),
    cpac: Math.round(Number(o.cpac || 0)),
    codser: Math.round(Number(o.codser || 0)) || id,
    scor: Math.round(Number(o.scor || 0)),
    canta: Math.round(Number(o.canta || 0)),
    ccera: Math.round(Number(o.ccera || 0)),
    cmetal: Math.round(Number(o.cmetal || 0)),
    datas: o.datas || null,
    valor: o.valor ?? '',
    obs: o.obs ?? '',
  };
  ordersById.set(id, rec);
  if (id > maxOrderId) maxOrderId = id;
}
for (const o of Object.values(runtimeChanges.orders ?? {})) {
  ordersById.set(o.id, o);
  if (o.id > maxOrderId) maxOrderId = o.id;
}

let ordersDesc: OrderRecord[] = Array.from(ordersById.values()).sort(
  (a, b) => b.id - a.id
);

const receivablesMap = new Map<number, StoredReceivable>();
for (const r of rawSeed.receivables ?? []) {
  receivablesMap.set(Number(r.id), {
    id: Number(r.id),
    data: r.data || null,
    ccli: Math.round(Number(r.ccli || 0)),
    cfor: Math.round(Number(r.cfor || 0)),
    venc: r.venc || null,
    valorv: r.valorv ?? '0',
    valorj: r.valorj ?? '0',
    valort: r.valort ?? '0',
    valord: r.valord ?? '0',
    valorl: r.valorl ?? '0',
    datapg: r.datapg || null,
    ref: r.ref ?? '',
  });
}
for (const r of Object.values(runtimeChanges.receivables ?? {})) {
  receivablesMap.set(r.id, r);
}
let maxReceivableId = Array.from(receivablesMap.keys()).reduce((a, b) => Math.max(a, b), 0);

const ledgerMap = new Map<number, LedgerEntry>();
for (const l of rawSeed.ledger ?? []) {
  ledgerMap.set(Number(l.id), {
    id: Number(l.id),
    data: l.data || null,
    desc1: l.desc1 ?? '',
    desc2: l.desc2 ?? '',
    valor: Number(l.valor || 0),
    cod: Math.round(Number(l.cod || 1)),
  });
}
for (const l of Object.values(runtimeChanges.ledger ?? {})) {
  ledgerMap.set(l.id, l);
}
let maxLedgerId = Array.from(ledgerMap.keys()).reduce((a, b) => Math.max(a, b), 0);

const agendaMap = new Map<number, AgendaItem>();
for (const a of rawSeed.agenda ?? []) {
  agendaMap.set(Number(a.id), {
    id: Number(a.id),
    data: a.data || null,
    hora: Number(a.hora || 0),
    desc1: a.desc1 ?? '',
    desc2: a.desc2 ?? '',
    desc3: a.desc3 ?? '',
  });
}
for (const a of Object.values(runtimeChanges.agenda ?? {})) {
  agendaMap.set(a.id, a);
}
let maxAgendaId = Array.from(agendaMap.keys()).reduce((a, b) => Math.max(a, b), 0);

const contactsMap = new Map<number, Contact>();
for (const c of rawSeed.contacts ?? []) {
  const id = Number(c.id ?? 0);
  if (!id) continue;
  contactsMap.set(id, {
    id,
    nome: c.nome ?? '',
    end: c.end ?? '',
    bairro: c.bairro ?? '',
    cep1: c.cep1 ?? '',
    cep2: c.cep2 ?? '',
    cid: c.cid ?? '',
    uf: c.uf ?? '',
    foner: c.foner ?? '',
    fonec: c.fonec ?? '',
    fonece: c.fonece ?? '',
    fonerc: c.fonerc ?? '',
    obs: c.obs ?? '',
  });
}
for (const c of Object.values(runtimeChanges.contacts ?? {})) {
  contactsMap.set(c.id, c);
}
let maxContactId = Array.from(contactsMap.keys()).reduce((a, b) => Math.max(a, b), 0);

const ceramicsMap = new Map<number, StoredCeramic>();
for (const e of rawSeed.e23_misc ?? []) {
  ceramicsMap.set(Number(e.id), {
    id: Number(e.id),
    reg: Math.round(Number(e.reg || 0)),
    cdent: Math.round(Number(e.cdent || 0)),
    cpac: Math.round(Number(e.cpac || 0)),
    ccor: Math.round(Number(e.ccor || 0)),
    desc1: e.desc1 ?? '',
    desc2: e.desc2 ?? '',
    desc3: e.desc3 ?? '',
    desc4: e.desc4 ?? '',
  });
}
for (const e of Object.values(runtimeChanges.ceramics ?? {})) {
  ceramicsMap.set(e.id, e);
}
let maxCeramicId = Array.from(ceramicsMap.keys()).reduce((a, b) => Math.max(a, b), 0);

export function parseValor(v: string | number | null | undefined): number {
  const s = String(v ?? '').trim();
  if (!s) return 0;
  let norm = s;
  if (norm.includes(',') && norm.includes('.')) {
    norm = norm.replace(/\./g, '').replace(',', '.');
  } else if (norm.includes(',')) {
    norm = norm.replace(',', '.');
  }
  const n = Number(norm);
  return Number.isFinite(n) ? n : 0;
}

function getOrderService(o: OrderRecord): OrderService | undefined {
  if (o.codser > 0) {
    return servicesById.get(o.codser) ?? servicesById.get(o.id);
  }
  return servicesById.get(o.id);
}

function isOrderPending(o: OrderRecord): boolean {
  const obsUpper = (o.obs || '').trim().toUpperCase();
  return !o.datas || obsUpper.includes('ANDAMENTO') || obsUpper.includes('PENDENTE');
}

function toOrderView(o: OrderRecord): OrderView {
  const svc = getOrderService(o);
  const desc1 = svc?.desc1 ?? '';
  const desc2 = svc?.desc2 ?? '';
  const dent = dentistById.get(o.cdent);
  return {
    id: o.id,
    datae: o.datae,
    cdent: o.cdent,
    dentista: dent?.nome ?? '',
    cpac: o.cpac,
    paciente: patientById.get(o.cpac) ?? '',
    codser: o.codser > 0 ? o.codser : o.id,
    desc1,
    desc2,
    servico: `${desc1} ${desc2}`.trim(),
    scor: o.scor,
    cor: o.scor > 0 ? (colorById.get(o.scor) ?? '') : '',
    canta: o.canta,
    antagonico: o.canta > 0 ? (antagonistById.get(o.canta) ?? '') : '',
    ccera: o.ccera,
    cera: o.ccera > 0 ? (waxById.get(o.ccera) ?? '') : '',
    cmetal: o.cmetal,
    metal: o.cmetal > 0 ? (metalById.get(o.cmetal) ?? '') : '',
    datas: o.datas,
    valor: o.valor,
    obs: o.obs,
    pendente: isOrderPending(o),
  };
}

export interface OrderFilter {
  q?: string;
  cdent?: number;
  status?: 'todos' | 'pendentes' | 'entregues';
  page?: number;
  pageSize?: number;
}

export function listOrders(filter: OrderFilter): {
  rows: OrderView[];
  total: number;
  mais: boolean;
  page: number;
} {
  const qTrim = (filter.q ?? '').trim();
  const qLower = qTrim.toLowerCase();
  const num = /^\d+$/.test(qTrim) ? Number(qTrim) : -1;
  const cdent = filter.cdent && filter.cdent > 0 ? filter.cdent : 0;
  const status = filter.status ?? 'todos';
  const pageSize = filter.pageSize ?? 40;
  const page = Math.max(filter.page ?? 1, 1);
  const offset = (page - 1) * pageSize;

  const matched: OrderRecord[] = [];

  for (const o of ordersDesc) {
    if (cdent && o.cdent !== cdent) continue;
    if (status === 'pendentes' && !isOrderPending(o)) continue;
    if (status === 'entregues' && isOrderPending(o)) continue;

    if (qTrim) {
      const dentista = dentistById.get(o.cdent)?.nome ?? '';
      const paciente = patientById.get(o.cpac) ?? '';
      const svc = getOrderService(o);
      const desc1 = svc?.desc1 ?? '';
      const desc2 = svc?.desc2 ?? '';
      const cor = o.scor > 0 ? (colorById.get(o.scor) ?? '') : '';
      const metal = o.cmetal > 0 ? (metalById.get(o.cmetal) ?? '') : '';

      const hit =
        o.id === num ||
        o.codser === num ||
        dentista.toLowerCase().includes(qLower) ||
        paciente.toLowerCase().includes(qLower) ||
        desc1.toLowerCase().includes(qLower) ||
        desc2.toLowerCase().includes(qLower) ||
        cor.toLowerCase().includes(qLower) ||
        metal.toLowerCase().includes(qLower) ||
        o.obs.toLowerCase().includes(qLower);

      if (!hit) continue;
    }

    matched.push(o);
  }

  const slice = matched.slice(offset, offset + pageSize);
  return {
    rows: slice.map(toOrderView),
    total: matched.length,
    mais: offset + pageSize < matched.length,
    page,
  };
}

export function getDashboardStats() {
  let semEntrega = 0;
  let emAndamento = 0;
  const anoAtual = String(new Date().getFullYear());
  let pedidosAno = 0;
  let faturamentoAno = 0;

  for (const o of ordersDesc) {
    if (!o.datas) semEntrega++;
    if ((o.obs || '').toUpperCase().includes('ANDAMENTO')) emAndamento++;
    const refDate = o.datae || o.datas || '';
    if (refDate.startsWith(anoAtual)) {
      pedidosAno++;
      faturamentoAno += parseValor(o.valor);
    }
  }

  return {
    totalPedidos: ordersDesc.length,
    ultimoRegistro: maxOrderId,
    dentistasAtivos: dentistById.size,
    pacientesTotal: patientById.size,
    pendentesEntrega: semEntrega,
    emAndamento,
    pedidosAno,
    faturamentoAno,
  };
}

export function getOrder(id: number): OrderView | null {
  const o = ordersById.get(id);
  return o ? toOrderView(o) : null;
}

export interface SaveOrderInput {
  id?: string;
  datae?: string;
  datas?: string;
  cdent?: string;
  paciente?: string;
  desc1?: string;
  desc2?: string;
  servico?: string;
  scor?: string;
  canta?: string;
  ccera?: string;
  cmetal?: string;
  valor?: string;
  obs?: string;
}

export function saveOrder(input: SaveOrderInput): number {
  const nome = (input.paciente ?? '').trim().toUpperCase();
  let pid = 0;
  if (nome) {
    const existingPid = patientIdByName.get(nome);
    if (existingPid !== undefined) {
      pid = existingPid;
    } else {
      maxPatientId += 1;
      pid = maxPatientId;
      patientById.set(pid, nome);
      patientIdByName.set(nome, pid);
      runtimeChanges.patients = runtimeChanges.patients ?? {};
      runtimeChanges.patients[String(pid)] = nome;
    }
  }

  const rawId = (input.id ?? '').trim();
  const isEdit = rawId !== '' && /^\d+$/.test(rawId);
  const oid = isEdit ? Number(rawId) : ++maxOrderId;

  const serviceId = oid;

  let d1 = (input.desc1 ?? '').trim();
  let d2 = (input.desc2 ?? '').trim();
  if (!d1 && !d2 && input.servico !== undefined) {
    const full = input.servico.trim();
    if (full.length <= 50) {
      d1 = full;
      d2 = '';
    } else {
      d1 = full.slice(0, 50).trim();
      d2 = full.slice(50).trim();
    }
  }

  const rec: OrderRecord = {
    id: oid,
    datae: (input.datae ?? '').trim() || null,
    cdent: Number(input.cdent || 0) || 0,
    cpac: pid,
    codser: serviceId,
    scor: Number(input.scor || 0) || 0,
    canta: Number(input.canta || 0) || 0,
    ccera: Number(input.ccera || 0) || 0,
    cmetal: Number(input.cmetal || 0) || 0,
    datas: (input.datas ?? '').trim() || null,
    valor: (input.valor ?? '').trim(),
    obs: (input.obs ?? '').trim(),
  };

  const existed = ordersById.has(oid);
  ordersById.set(oid, rec);

  if (existed) {
    const idx = ordersDesc.findIndex((item) => item.id === oid);
    if (idx !== -1) {
      ordersDesc[idx] = rec;
    } else {
      ordersDesc.push(rec);
      ordersDesc.sort((a, b) => b.id - a.id);
    }
  } else {
    ordersDesc.unshift(rec);
    if (ordersDesc.length > 1 && ordersDesc[0].id < ordersDesc[1].id) {
      ordersDesc.sort((a, b) => b.id - a.id);
    }
  }

  const svc: OrderService = {
    id: serviceId,
    desc1: d1,
    desc2: d2,
  };
  servicesById.set(serviceId, svc);

  runtimeChanges.orders = runtimeChanges.orders ?? {};
  runtimeChanges.orders[String(oid)] = rec;
  runtimeChanges.services = runtimeChanges.services ?? {};
  runtimeChanges.services[String(serviceId)] = svc;
  flushChanges();

  return oid;
}

export function getLookups() {
  return {
    dentists: getDentists(),
    colors: [...colorsList],
    antagonists: [...antagonistsList],
    waxes: [...waxesList],
    metals: [...metalsList],
    paymentMethods: [...paymentMethodsList],
  };
}

export function addLookupItem(
  type: 'cor' | 'metal' | 'forma',
  label: string
): void {
  const clean = label.trim().toUpperCase();
  if (!clean) return;
  if (type === 'cor') {
    const id = colorsList.reduce((m, x) => Math.max(m, x.id), 0) + 1;
    const item = { id, cor: clean };
    colorsList.push(item);
    colorById.set(id, clean);
    runtimeChanges.colors = [...(runtimeChanges.colors ?? []), item];
  } else if (type === 'metal') {
    const id = metalsList.reduce((m, x) => Math.max(m, x.id), 0) + 1;
    const item = { id, desc: clean };
    metalsList.push(item);
    metalById.set(id, clean);
    runtimeChanges.metals = [...(runtimeChanges.metals ?? []), item];
  } else if (type === 'forma') {
    const id = paymentMethodsList.reduce((m, x) => Math.max(m, x.id), 0) + 1;
    const item = { id, desc: clean };
    paymentMethodsList.push(item);
    paymentMethodById.set(id, clean);
    runtimeChanges.paymentMethods = [...(runtimeChanges.paymentMethods ?? []), item];
  }
  flushChanges();
}

export function getDentists(): Dentist[] {
  return Array.from(dentistById.values()).sort((a, b) =>
    a.nome.localeCompare(b.nome, 'pt-BR')
  );
}

export function listDentistSummaries(q = ''): DentistSummary[] {
  const stats = new Map<number, { count: number; last: string | null; total: number }>();
  for (const o of ordersDesc) {
    const cur = stats.get(o.cdent) ?? { count: 0, last: null, total: 0 };
    cur.count += 1;
    cur.total += parseValor(o.valor);
    const dt = o.datas || o.datae || null;
    if (dt && (!cur.last || dt > cur.last)) cur.last = dt;
    stats.set(o.cdent, cur);
  }

  const qLower = q.trim().toLowerCase();
  const num = /^\d+$/.test(q.trim()) ? Number(q.trim()) : -1;

  return getDentists()
    .filter((d) => {
      if (!qLower) return true;
      return (
        d.id === num ||
        d.nome.toLowerCase().includes(qLower) ||
        d.cid.toLowerCase().includes(qLower) ||
        d.fone.toLowerCase().includes(qLower) ||
        d.coml.toLowerCase().includes(qLower)
      );
    })
    .map((d) => {
      const s = stats.get(d.id);
      return {
        ...d,
        totalPedidos: s?.count ?? 0,
        ultimoPedido: s?.last ?? null,
        totalValor: s?.total ?? 0,
      };
    });
}

export function getDentist(id: number): Dentist | null {
  return dentistById.get(id) ?? null;
}

export function getDentistReport(id: number): {
  dentist: Dentist | null;
  orders: OrderView[];
  totalValor: number;
} {
  const dentist = dentistById.get(id) ?? null;
  if (!dentist) return { dentist: null, orders: [], totalValor: 0 };
  const list: OrderView[] = [];
  let totalValor = 0;
  for (const o of ordersDesc) {
    if (o.cdent === id) {
      list.push(toOrderView(o));
      totalValor += parseValor(o.valor);
    }
  }
  return { dentist, orders: list, totalValor };
}

export function saveDentist(input: Partial<Dentist> & { id?: string | number }): number {
  const rawId = String(input.id ?? '').trim();
  const id = rawId && /^\d+$/.test(rawId) ? Number(rawId) : ++maxDentistId;
  const rec: Dentist = {
    id,
    nome: (input.nome ?? '').trim().toUpperCase(),
    end: (input.end ?? '').trim().toUpperCase(),
    bairro: (input.bairro ?? '').trim().toUpperCase(),
    cep1: (input.cep1 ?? '').trim(),
    cep2: (input.cep2 ?? '').trim(),
    cid: (input.cid ?? '').trim().toUpperCase(),
    uf: (input.uf ?? '').trim().toUpperCase(),
    fone: (input.fone ?? '').trim(),
    coml: (input.coml ?? '').trim(),
    endcob: (input.endcob ?? '').trim().toUpperCase(),
    data1: (input.data1 ?? '').trim(),
    data2: (input.data2 ?? '').trim(),
  };
  dentistById.set(id, rec);
  runtimeChanges.dentists = runtimeChanges.dentists ?? {};
  runtimeChanges.dentists[String(id)] = rec;
  flushChanges();
  return id;
}

export function searchPatients(q: string): string[] {
  const t = q.trim().toUpperCase();
  if (t.length < 2) return [];
  const results: string[] = [];
  for (const name of patientById.values()) {
    if (name.toUpperCase().includes(t)) {
      results.push(name);
    }
  }
  results.sort((a, b) => {
    const aStarts = a.toUpperCase().startsWith(t) ? 0 : 1;
    const bStarts = b.toUpperCase().startsWith(t) ? 0 : 1;
    if (aStarts !== bStarts) return aStarts - bStarts;
    return a.localeCompare(b, 'pt-BR');
  });
  return results.slice(0, 15);
}

export function getPatient(id: number): Patient | null {
  const nome = patientById.get(id);
  return nome !== undefined ? { id, paciente: nome } : null;
}

export function listPatients(q = '', page = 1, pageSize = 50): {
  rows: PatientSummary[];
  total: number;
  mais: boolean;
} {
  const counts = new Map<number, { count: number; last: string | null }>();
  for (const o of ordersDesc) {
    if (!o.cpac) continue;
    const cur = counts.get(o.cpac) ?? { count: 0, last: null };
    cur.count += 1;
    const dt = o.datas || o.datae || null;
    if (dt && (!cur.last || dt > cur.last)) cur.last = dt;
    counts.set(o.cpac, cur);
  }

  const qLower = q.trim().toLowerCase();
  const num = /^\d+$/.test(q.trim()) ? Number(q.trim()) : -1;

  const all: PatientSummary[] = [];
  for (const [id, paciente] of patientById.entries()) {
    if (qLower && id !== num && !paciente.toLowerCase().includes(qLower)) continue;
    const s = counts.get(id);
    all.push({
      id,
      paciente,
      totalPedidos: s?.count ?? 0,
      ultimoPedido: s?.last ?? null,
    });
  }
  all.sort((a, b) => b.id - a.id);

  const offset = (Math.max(page, 1) - 1) * pageSize;
  return {
    rows: all.slice(offset, offset + pageSize),
    total: all.length,
    mais: offset + pageSize < all.length,
  };
}

export function savePatient(idInput: string | number | undefined, nomeInput: string): number {
  const nome = nomeInput.trim().toUpperCase();
  if (!nome) return 0;
  const rawId = String(idInput ?? '').trim();
  const id = rawId && /^\d+$/.test(rawId) ? Number(rawId) : ++maxPatientId;
  patientById.set(id, nome);
  patientIdByName.set(nome, id);
  runtimeChanges.patients = runtimeChanges.patients ?? {};
  runtimeChanges.patients[String(id)] = nome;
  flushChanges();
  return id;
}

export function listReceivables(filter: 'todos' | 'abertos' | 'pagos' = 'todos'): Receivable[] {
  return Array.from(receivablesMap.values())
    .sort((a, b) => b.id - a.id)
    .filter((r) => {
      if (filter === 'abertos') return !r.datapg;
      if (filter === 'pagos') return Boolean(r.datapg);
      return true;
    })
    .map((r) => ({
      ...r,
      cliente: dentistById.get(r.ccli)?.nome ?? '',
      forma: paymentMethodById.get(r.cfor) ?? '',
    }));
}

export function saveReceivable(input: {
  data?: string;
  ccli?: string;
  cfor?: string;
  venc?: string;
  valorv?: string;
  valorj?: string;
  valord?: string;
  datapg?: string;
  ref?: string;
}): number {
  const id = ++maxReceivableId;
  const vv = parseValor(input.valorv);
  const vj = parseValor(input.valorj);
  const vt = vv + vj;
  const vd = parseValor(input.valord);
  const vl = vt - vd;
  const rec: StoredReceivable = {
    id,
    data: (input.data ?? '').trim() || new Date().toISOString().slice(0, 10),
    ccli: Number(input.ccli || 0) || 0,
    cfor: Number(input.cfor || 0) || 0,
    venc: (input.venc ?? '').trim() || null,
    valorv: vv.toFixed(2),
    valorj: vj.toFixed(2),
    valort: vt.toFixed(2),
    valord: vd.toFixed(2),
    valorl: vl.toFixed(2),
    datapg: (input.datapg ?? '').trim() || null,
    ref: (input.ref ?? '').trim().toUpperCase(),
  };
  receivablesMap.set(id, rec);
  runtimeChanges.receivables = runtimeChanges.receivables ?? {};
  runtimeChanges.receivables[String(id)] = rec;
  flushChanges();
  return id;
}

export function markReceivablePaid(id: number): void {
  const rec = receivablesMap.get(id);
  if (rec && !rec.datapg) {
    rec.datapg = new Date().toISOString().slice(0, 10);
    runtimeChanges.receivables = runtimeChanges.receivables ?? {};
    runtimeChanges.receivables[String(id)] = rec;
    flushChanges();
  }
}

export function listLedger(codFilter = 0): {
  entries: LedgerEntry[];
  totalEntradas: number;
  totalSaidas: number;
  saldo: number;
} {
  let totalEntradas = 0;
  let totalSaidas = 0;
  const all = Array.from(ledgerMap.values());
  for (const e of all) {
    if (e.cod === 1) totalEntradas += e.valor;
    else totalSaidas += e.valor;
  }
  const entries = all
    .filter((e) => (codFilter ? e.cod === codFilter : true))
    .sort((a, b) => b.id - a.id);

  return {
    entries,
    totalEntradas,
    totalSaidas,
    saldo: totalEntradas - totalSaidas,
  };
}

export function addLedgerEntry(input: {
  data?: string;
  desc1?: string;
  desc2?: string;
  valor?: string;
  cod?: string;
}): number {
  const id = ++maxLedgerId;
  const entry: LedgerEntry = {
    id,
    data: (input.data ?? '').trim() || new Date().toISOString().slice(0, 10),
    desc1: (input.desc1 ?? '').trim().toUpperCase(),
    desc2: (input.desc2 ?? '').trim().toUpperCase(),
    valor: parseValor(input.valor),
    cod: Number(input.cod) === 2 ? 2 : 1,
  };
  ledgerMap.set(id, entry);
  runtimeChanges.ledger = runtimeChanges.ledger ?? {};
  runtimeChanges.ledger[String(id)] = entry;
  flushChanges();
  return id;
}

export function listAgenda(): AgendaItem[] {
  return Array.from(agendaMap.values()).sort((a, b) => b.id - a.id);
}

export function addAgendaItem(input: {
  data?: string;
  hora?: string;
  desc1?: string;
  desc2?: string;
  desc3?: string;
}): number {
  const id = ++maxAgendaId;
  const item: AgendaItem = {
    id,
    data: (input.data ?? '').trim() || new Date().toISOString().slice(0, 10),
    hora: Number((input.hora ?? '0').replace(':', '.')) || 0,
    desc1: (input.desc1 ?? '').trim().toUpperCase(),
    desc2: (input.desc2 ?? '').trim().toUpperCase(),
    desc3: (input.desc3 ?? '').trim().toUpperCase(),
  };
  agendaMap.set(id, item);
  runtimeChanges.agenda = runtimeChanges.agenda ?? {};
  runtimeChanges.agenda[String(id)] = item;
  flushChanges();
  return id;
}

export function deleteAgendaItem(id: number): void {
  agendaMap.delete(id);
  if (runtimeChanges.agenda) {
    delete runtimeChanges.agenda[String(id)];
    flushChanges();
  }
}

export function getContact(id: number): Contact | null {
  return contactsMap.get(id) ?? null;
}

export function listContacts(q = ''): Contact[] {
  const qLower = q.trim().toLowerCase();
  return Array.from(contactsMap.values())
    .filter((c) => {
      if (!qLower) return true;
      return (
        c.nome.toLowerCase().includes(qLower) ||
        c.cid.toLowerCase().includes(qLower) ||
        c.foner.toLowerCase().includes(qLower) ||
        c.fonec.toLowerCase().includes(qLower) ||
        c.fonece.toLowerCase().includes(qLower) ||
        c.obs.toLowerCase().includes(qLower)
      );
    })
    .sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR'));
}

export function saveContact(input: Partial<Contact> & { id?: string | number }): number {
  const rawId = String(input.id ?? '').trim();
  const id = rawId && /^\d+$/.test(rawId) ? Number(rawId) : ++maxContactId;
  const rec: Contact = {
    id,
    nome: (input.nome ?? '').trim().toUpperCase(),
    end: (input.end ?? '').trim().toUpperCase(),
    bairro: (input.bairro ?? '').trim().toUpperCase(),
    cep1: (input.cep1 ?? '').trim(),
    cep2: (input.cep2 ?? '').trim(),
    cid: (input.cid ?? '').trim().toUpperCase(),
    uf: (input.uf ?? '').trim().toUpperCase(),
    foner: (input.foner ?? '').trim(),
    fonec: (input.fonec ?? '').trim(),
    fonece: (input.fonece ?? '').trim(),
    fonerc: (input.fonerc ?? '').trim(),
    obs: (input.obs ?? '').trim().toUpperCase(),
  };
  contactsMap.set(id, rec);
  runtimeChanges.contacts = runtimeChanges.contacts ?? {};
  runtimeChanges.contacts[String(id)] = rec;
  flushChanges();
  return id;
}

export function listCeramics(): CeramicFiring[] {
  return Array.from(ceramicsMap.values())
    .sort((a, b) => b.id - a.id)
    .map((e) => ({
      ...e,
      dentista: dentistById.get(e.cdent)?.nome ?? '',
      paciente: patientById.get(e.cpac) ?? '',
      cor: e.ccor > 0 ? (colorById.get(e.ccor) ?? '') : '',
    }));
}

export function addCeramic(input: {
  reg?: string;
  cdent?: string;
  paciente?: string;
  ccor?: string;
  desc1?: string;
  desc2?: string;
  desc3?: string;
  desc4?: string;
}): number {
  const id = ++maxCeramicId;
  const nomePac = (input.paciente ?? '').trim().toUpperCase();
  const cpac = nomePac ? (patientIdByName.get(nomePac) ?? 0) : 0;
  const item: StoredCeramic = {
    id,
    reg: Number(input.reg || 0) || 0,
    cdent: Number(input.cdent || 0) || 0,
    cpac,
    ccor: Number(input.ccor || 0) || 0,
    desc1: (input.desc1 ?? '').trim().toUpperCase(),
    desc2: (input.desc2 ?? '').trim().toUpperCase(),
    desc3: (input.desc3 ?? '').trim().toUpperCase(),
    desc4: (input.desc4 ?? '').trim().toUpperCase(),
  };
  ceramicsMap.set(id, item);
  runtimeChanges.ceramics = runtimeChanges.ceramics ?? {};
  runtimeChanges.ceramics[String(id)] = item;
  flushChanges();
  return id;
}
