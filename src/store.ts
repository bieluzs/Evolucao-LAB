import fs from 'node:fs';
import path from 'node:path';

/**
 * Evolucao Lab - Camada de Dados em Memoria com Persistencia Local
 * ----------------------------------------------------------------
 * Carrega os dados iniciais de `data/seed.json` e grava todas as
 * alteracoes (pedidos, pecas, dentistas, pacientes, metais, cores,
 * financeiro, agenda e contatos) em `data/runtime_changes.json`.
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
  pendentesCount: number;
  ultimoPedido: string | null;
  totalValor: number;
}

export interface Patient {
  id: number;
  paciente: string;
}

export interface PatientSummary extends Patient {
  totalPedidos: number;
  totalValor: number;
  ultimoPedido: string | null;
}

export interface OrderService {
  id: number;
  desc1: string;
  desc2: string;
}

export interface ServiceSummary extends OrderService {
  usosCount: number;
  totalValor: number;
}

export interface Color {
  id: number;
  cor: string;
  ativo: boolean;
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
  ativo: boolean;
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
  pesoGrama?: string;
  pesoPeca?: string;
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
  pesoGrama: string;
  pesoPeca: string;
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
  ativo: boolean;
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
  deletedPatients?: number[];
  services?: Record<string, OrderService>;
  deletedServices?: number[];
  orders?: Record<string, OrderRecord>;
  deletedOrders?: number[];
  colors?: Record<string, Color>;
  metals?: Record<string, Metal>;
  antagonists?: Record<string, Antagonist>;
  waxes?: Record<string, Wax>;
  paymentMethods?: Record<string, PaymentMethod>;
  receivables?: Record<string, StoredReceivable>;
  deletedReceivables?: number[];
  ledger?: Record<string, LedgerEntry>;
  deletedLedger?: number[];
  agenda?: Record<string, AgendaItem>;
  deletedAgenda?: number[];
  contacts?: Record<string, Contact>;
  deletedContacts?: number[];
  ceramics?: Record<string, StoredCeramic>;
  deletedCeramics?: number[];
  labConfig?: LabConfig;
}

export interface LabConfig {
  nome: string;
  endereco: string;
  cidadeUf: string;
  telefone: string;
}

export interface LabViewConfig extends LabConfig {
  linhaResumo: string;
  linhaCompleta: string;
  logoUrl: string;
}

const DEFAULT_LAB_CONFIG: LabConfig = {
  nome: 'EVOLUÇÃO — Laboratório de Prótese Dentária',
  endereco: 'Rua Franca, 110 · Centro',
  cidadeUf: 'Andradas/MG',
  telefone: '',
};

const DEFAULT_ACTIVE_METAL_IDS = new Set([1, 2, 3, 4, 6]);

const dataDir = path.resolve(process.cwd(), 'data');

/* ----- Cidades: padroniza grafia para nao aparecer a mesma cidade varias vezes ----- */
const UF_CODES = new Set(['AC','AL','AP','AM','BA','CE','DF','ES','GO','MA','MT','MS','MG','PA','PB','PR','PE','PI','RJ','RN','RS','RO','RR','SC','SP','SE','TO']);
const CITY_FIXES: Record<string, string> = {
  'POCOS DE CLADAS': 'POCOS DE CALDAS',
  'SAO APULO': 'SAO PAULO',
  'SAO PAO PAULO': 'SAO PAULO',
  '55O DE JANEIRO': 'RIO DE JANEIRO',
};
const KNOWN_CITY_UF: Record<string, string> = {
  'SAO PAULO': 'SP',
  'RIO DE JANEIRO': 'RJ',
  'POCOS DE CALDAS': 'MG',
  'ANDRADAS': 'MG',
  'SAO JOSE DOS CAMPOS': 'SP',
  'CAMPINAS': 'SP',
  'BELO HORIZONTE': 'MG',
};

function normText(s: string | undefined | null): string {
  return String(s ?? '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/\s+/g, ' ')
    .trim()
    .toUpperCase();
}

export function canonCity(rawCity: string | undefined | null, rawUf?: string | null): { cid: string; uf: string } {
  let city = normText(rawCity);
  let uf = normText(rawUf);
  const idx = city.lastIndexOf(' ');
  if (idx > 0) {
    const tail = city.slice(idx + 1);
    if (UF_CODES.has(tail) && tail === uf) city = city.slice(0, idx);
  }
  city = CITY_FIXES[city] ?? city;
  if (KNOWN_CITY_UF[city]) uf = KNOWN_CITY_UF[city];
  return { cid: city, uf };
}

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

// --- Dentistas ---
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

// --- Pacientes ---
const deletedPatientsSet = new Set<number>(runtimeChanges.deletedPatients ?? []);
const patientById = new Map<number, string>();
const patientIdByName = new Map<string, number>();
let maxPatientId = 0;
for (const p of rawSeed.patients ?? []) {
  const id = Number(p.id);
  if (deletedPatientsSet.has(id)) continue;
  const nome = (p.paciente ?? '').trim();
  patientById.set(id, nome);
  if (nome && !patientIdByName.has(nome.toUpperCase())) {
    patientIdByName.set(nome.toUpperCase(), id);
  }
  if (id > maxPatientId) maxPatientId = id;
}
for (const [k, nome] of Object.entries(runtimeChanges.patients ?? {})) {
  const id = Number(k);
  if (deletedPatientsSet.has(id)) continue;
  patientById.set(id, nome);
  if (nome) patientIdByName.set(nome.toUpperCase(), id);
  if (id > maxPatientId) maxPatientId = id;
}

// --- Pecas e Servicos (E3) ---
const deletedServicesSet = new Set<number>(runtimeChanges.deletedServices ?? []);
const servicesById = new Map<number, OrderService>();
let maxServiceId = 0;
for (const s of rawSeed.order_services ?? []) {
  const id = Number(s.id);
  if (deletedServicesSet.has(id)) continue;
  servicesById.set(id, {
    id,
    desc1: s.desc1 ?? '',
    desc2: s.desc2 ?? '',
  });
  if (id > maxServiceId) maxServiceId = id;
}
for (const s of Object.values(runtimeChanges.services ?? {})) {
  if (deletedServicesSet.has(s.id)) continue;
  servicesById.set(s.id, s);
  if (s.id > maxServiceId) maxServiceId = s.id;
}

// --- Cores (E4) ---
const colorsMap = new Map<number, Color>();
for (const c of rawSeed.colors ?? []) {
  const id = Number(c.id);
  colorsMap.set(id, { id, cor: c.cor ?? '', ativo: true });
}
for (const c of Object.values(runtimeChanges.colors ?? {})) {
  colorsMap.set(c.id, c);
}

// --- Antagonicos (E5) - deduplicado (1=SIM, 2=NAO) ---
const antagonistsMap = new Map<number, Antagonist>();
for (const a of rawSeed.antagonists ?? []) {
  antagonistsMap.set(Number(a.id), { id: Number(a.id), anta: a.anta ?? '' });
}
for (const a of Object.values(runtimeChanges.antagonists ?? {})) {
  antagonistsMap.set(a.id, a);
}

// --- Relacao em Cera (E6) - deduplicado (1=SIM, 2=NAO) ---
const waxesMap = new Map<number, Wax>();
for (const w of rawSeed.waxes ?? []) {
  waxesMap.set(Number(w.id), { id: Number(w.id), cera: w.cera ?? '' });
}
for (const w of Object.values(runtimeChanges.waxes ?? {})) {
  waxesMap.set(w.id, w);
}

// --- Metais (E7) - por padrao apenas 1..4 e 6 ativos ---
const metalsMap = new Map<number, Metal>();
for (const m of rawSeed.metals ?? []) {
  const id = Number(m.id);
  metalsMap.set(id, {
    id,
    desc: m.desc ?? '',
    ativo: DEFAULT_ACTIVE_METAL_IDS.has(id),
  });
}
for (const m of Object.values(runtimeChanges.metals ?? {})) {
  metalsMap.set(m.id, m);
}

// --- Formas de Pagamento (E10) ---
const paymentMethodsMap = new Map<number, PaymentMethod>();
for (const pm of rawSeed.e10_misc ?? []) {
  const id = Number(pm.id);
  paymentMethodsMap.set(id, { id, desc: pm.desc ?? '', ativo: true });
}
for (const pm of Object.values(runtimeChanges.paymentMethods ?? {})) {
  paymentMethodsMap.set(pm.id, pm);
}

// --- Pedidos (E8) ---
const deletedOrdersSet = new Set<number>(runtimeChanges.deletedOrders ?? []);
const ordersById = new Map<number, OrderRecord>();
let maxOrderId = 0;
for (const o of rawSeed.orders ?? []) {
  const id = Number(o.id);
  if (deletedOrdersSet.has(id)) continue;
  const datasClean = (o.datas || '').trim() || (o.datae || '2026-01-01');
  const obsRaw = (o.obs || '').trim();
  const obsClean = /^(ok|0k|em andamento|pendente)$/i.test(obsRaw) ? '' : obsRaw;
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
    datas: datasClean,
    valor: o.valor ?? '',
    obs: obsClean,
    pesoGrama: (o as any).pesoGrama ?? '',
    pesoPeca: (o as any).pesoPeca ?? '',
  };
  ordersById.set(id, rec);
  if (id > maxOrderId) maxOrderId = id;
}
for (const o of Object.values(runtimeChanges.orders ?? {})) {
  if (deletedOrdersSet.has(o.id)) continue;
  const datasClean = (o.datas || '').trim() || (o.datae || '2026-01-01');
  const obsRaw = (o.obs || '').trim();
  const obsClean = /^(ok|0k|em andamento|pendente)$/i.test(obsRaw) ? '' : obsRaw;
  const rec: OrderRecord = {
    ...o,
    datas: datasClean,
    obs: obsClean,
  };
  ordersById.set(o.id, rec);
  if (o.id > maxOrderId) maxOrderId = o.id;
}

// Prunar pacientes sem pedidos
const patientIdsWithOrders = new Set<number>();
for (const o of ordersById.values()) {
  if (o.cpac > 0) patientIdsWithOrders.add(o.cpac);
}
for (const pid of Array.from(patientById.keys())) {
  if (!patientIdsWithOrders.has(pid)) {
    patientById.delete(pid);
  }
}
for (const [name, pid] of Array.from(patientIdByName.entries())) {
  if (!patientIdsWithOrders.has(pid)) {
    patientIdByName.delete(name);
  }
}

let ordersDesc: OrderRecord[] = Array.from(ordersById.values()).sort(
  (a, b) => b.id - a.id
);

function rebuildOrdersDesc(): void {
  ordersDesc = Array.from(ordersById.values()).sort((a, b) => b.id - a.id);
}

// --- Contas a Receber (E9) ---
const deletedReceivablesSet = new Set<number>(runtimeChanges.deletedReceivables ?? []);
const receivablesMap = new Map<number, StoredReceivable>();
for (const r of rawSeed.receivables ?? []) {
  const id = Number(r.id);
  if (deletedReceivablesSet.has(id)) continue;
  receivablesMap.set(id, {
    id,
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
  if (!deletedReceivablesSet.has(r.id)) receivablesMap.set(r.id, r);
}
let maxReceivableId = Array.from(receivablesMap.keys()).reduce((a, b) => Math.max(a, b), 0);

// --- Livro Caixa (E17) ---
const deletedLedgerSet = new Set<number>(runtimeChanges.deletedLedger ?? []);
const ledgerMap = new Map<number, LedgerEntry>();
for (const l of rawSeed.ledger ?? []) {
  const id = Number(l.id);
  if (deletedLedgerSet.has(id)) continue;
  ledgerMap.set(id, {
    id,
    data: l.data || null,
    desc1: l.desc1 ?? '',
    desc2: l.desc2 ?? '',
    valor: Number(l.valor || 0),
    cod: Math.round(Number(l.cod || 1)),
  });
}
for (const l of Object.values(runtimeChanges.ledger ?? {})) {
  if (!deletedLedgerSet.has(l.id)) ledgerMap.set(l.id, l);
}
let maxLedgerId = Array.from(ledgerMap.keys()).reduce((a, b) => Math.max(a, b), 0);

// --- Agenda (E20) ---
const deletedAgendaSet = new Set<number>(runtimeChanges.deletedAgenda ?? []);
const agendaMap = new Map<number, AgendaItem>();
for (const a of rawSeed.agenda ?? []) {
  const id = Number(a.id);
  if (deletedAgendaSet.has(id)) continue;
  agendaMap.set(id, {
    id,
    data: a.data || null,
    hora: Number(a.hora || 0),
    desc1: a.desc1 ?? '',
    desc2: a.desc2 ?? '',
    desc3: a.desc3 ?? '',
  });
}
for (const a of Object.values(runtimeChanges.agenda ?? {})) {
  if (!deletedAgendaSet.has(a.id)) agendaMap.set(a.id, a);
}
let maxAgendaId = Array.from(agendaMap.keys()).reduce((a, b) => Math.max(a, b), 0);

// --- Contatos / Telefones (E22) ---
const deletedContactsSet = new Set<number>(runtimeChanges.deletedContacts ?? []);
const contactsMap = new Map<number, Contact>();
for (const c of rawSeed.contacts ?? []) {
  const id = Number(c.id ?? 0);
  if (!id || deletedContactsSet.has(id)) continue;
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
  if (!deletedContactsSet.has(c.id)) contactsMap.set(c.id, c);
}
let maxContactId = Array.from(contactsMap.keys()).reduce((a, b) => Math.max(a, b), 0);

// --- Queima de Ceramica (E23) ---
const deletedCeramicsSet = new Set<number>(runtimeChanges.deletedCeramics ?? []);
const ceramicsMap = new Map<number, StoredCeramic>();
for (const e of rawSeed.e23_misc ?? []) {
  const id = Number(e.id);
  if (deletedCeramicsSet.has(id)) continue;
  ceramicsMap.set(id, {
    id,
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
  if (!deletedCeramicsSet.has(e.id)) ceramicsMap.set(e.id, e);
}
let maxCeramicId = Array.from(ceramicsMap.keys()).reduce((a, b) => Math.max(a, b), 0);

// ---------------------------------------------------------------------------
// Helpers gerais
// ---------------------------------------------------------------------------
export type SortDir = 'asc' | 'desc';

const ptCollator = new Intl.Collator('pt-BR', { numeric: true, sensitivity: 'base' });

function cmpText(a: string | null | undefined, b: string | null | undefined, dir: SortDir): number {
  const sa = (a ?? '').trim();
  const sb = (b ?? '').trim();
  if (!sa && !sb) return 0;
  if (!sa) return 1;
  if (!sb) return -1;
  const r = ptCollator.compare(sa, sb);
  return dir === 'asc' ? r : -r;
}

function cmpDate(a: string | null | undefined, b: string | null | undefined, dir: SortDir): number {
  const sa = (a ?? '').trim();
  const sb = (b ?? '').trim();
  if (!sa && !sb) return 0;
  if (!sa) return 1;
  if (!sb) return -1;
  const r = sa < sb ? -1 : sa > sb ? 1 : 0;
  return dir === 'asc' ? r : -r;
}

function cmpNum(a: number, b: number, dir: SortDir): number {
  return dir === 'asc' ? a - b : b - a;
}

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

function normalizeUniqueOptions<T extends { id: number }>(
  items: T[],
  getLabel: (item: T) => string
): T[] {
  const seen = new Set<string>();
  const out: T[] = [];
  for (const item of items) {
    const key = getLabel(item).trim().toUpperCase();
    if (!key || seen.has(key)) continue;
    seen.add(key);
    out.push(item);
  }
  return out;
}

function normalizeAntagonistId(rawId: number): number {
  if (rawId === 3) return 1; // No DOS antigo, ID 3 era duplicado de "SIM"
  return rawId;
}

function normalizeWaxId(rawId: number): number {
  if (rawId === 3) return 2; // No DOS antigo, ID 3 era duplicado de "NAO"
  return rawId;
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
  const normAnta = normalizeAntagonistId(o.canta);
  const normWax = normalizeWaxId(o.ccera);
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
    cor: o.scor > 0 ? (colorsMap.get(o.scor)?.cor ?? '') : '',
    canta: normAnta,
    antagonico: normAnta > 0 ? (antagonistsMap.get(normAnta)?.anta ?? '') : '',
    ccera: normWax,
    cera: normWax > 0 ? (waxesMap.get(normWax)?.cera ?? '') : '',
    cmetal: o.cmetal,
    metal: o.cmetal > 0 ? (metalsMap.get(o.cmetal)?.desc ?? '') : '',
    datas: o.datas,
    valor: o.valor,
    obs: o.obs,
    pesoGrama: o.pesoGrama ?? '',
    pesoPeca: o.pesoPeca ?? '',
    pendente: isOrderPending(o),
  };
}

// ---------------------------------------------------------------------------
// Pedidos (Livro de Registro)
// ---------------------------------------------------------------------------
export type OrderSortKey = 'id' | 'datae' | 'dentista' | 'paciente' | 'servico' | 'datas' | 'valor' | 'obs';

export interface OrderFilter {
  q?: string;
  cdent?: number;
  cpac?: number;
  scor?: number;
  cmetal?: number;
  status?: 'todos' | 'pendentes' | 'sem_entrega' | 'entregues';
  de?: string;
  ate?: string;
  sort?: OrderSortKey;
  dir?: SortDir;
  ordem?: 'recentes' | 'antigos' | 'maior_valor' | 'menor_valor';
  page?: number;
  pageSize?: number;
}

function resolveOrderSort(filter: OrderFilter): { sort: OrderSortKey; dir: SortDir } {
  if (filter.sort) {
    return { sort: filter.sort, dir: filter.dir === 'asc' ? 'asc' : 'desc' };
  }
  if (filter.ordem === 'antigos') return { sort: 'id', dir: 'asc' };
  if (filter.ordem === 'maior_valor') return { sort: 'valor', dir: 'desc' };
  if (filter.ordem === 'menor_valor') return { sort: 'valor', dir: 'asc' };
  return { sort: 'id', dir: filter.dir === 'asc' ? 'asc' : 'desc' };
}

export function listOrders(filter: OrderFilter): {
  rows: OrderView[];
  total: number;
  totalValorFiltrado: number;
  mais: boolean;
  page: number;
  sort: OrderSortKey;
  dir: SortDir;
} {
  const qTrim = (filter.q ?? '').trim();
  const qLower = qTrim.toLowerCase();
  const num = /^\d+$/.test(qTrim) ? Number(qTrim) : -1;
  const cdent = filter.cdent && filter.cdent > 0 ? filter.cdent : 0;
  const cpac = filter.cpac && filter.cpac > 0 ? filter.cpac : 0;
  const scor = filter.scor && filter.scor > 0 ? filter.scor : 0;
  const cmetal = filter.cmetal && filter.cmetal > 0 ? filter.cmetal : 0;
  const status = filter.status ?? 'todos';
  const de = (filter.de ?? '').trim();
  const ate = (filter.ate ?? '').trim();
  const { sort, dir } = resolveOrderSort(filter);
  const pageSize = filter.pageSize ?? 40;
  const page = Math.max(filter.page ?? 1, 1);
  const offset = (page - 1) * pageSize;

  const matched: OrderRecord[] = [];
  let totalValorFiltrado = 0;

  for (const o of ordersDesc) {
    if (cdent && o.cdent !== cdent) continue;
    if (cpac && o.cpac !== cpac) continue;
    if (scor && o.scor !== scor) continue;
    if (cmetal && o.cmetal !== cmetal) continue;
    if (status === 'pendentes' && !isOrderPending(o)) continue;
    if (status === 'sem_entrega' && Boolean(o.datas)) continue;
    if (status === 'entregues' && isOrderPending(o)) continue;

    const refDate = o.datas || o.datae || '';
    if (de && (!refDate || refDate < de)) continue;
    if (ate && (!refDate || refDate > ate)) continue;

    if (qTrim) {
      const dentista = dentistById.get(o.cdent)?.nome ?? '';
      const paciente = patientById.get(o.cpac) ?? '';
      const svc = getOrderService(o);
      const desc1 = svc?.desc1 ?? '';
      const desc2 = svc?.desc2 ?? '';
      const cor = o.scor > 0 ? (colorsMap.get(o.scor)?.cor ?? '') : '';
      const metal = o.cmetal > 0 ? (metalsMap.get(o.cmetal)?.desc ?? '') : '';

      const hit =
        o.id === num ||
        o.codser === num ||
        o.cpac === num ||
        o.cdent === num ||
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
    totalValorFiltrado += parseValor(o.valor);
  }

  if (!(sort === 'id' && dir === 'desc')) {
    matched.sort((a, b) => {
      let r = 0;
      if (sort === 'id') r = cmpNum(a.id, b.id, dir);
      else if (sort === 'datae') r = cmpDate(a.datae, b.datae, dir);
      else if (sort === 'datas') r = cmpDate(a.datas, b.datas, dir);
      else if (sort === 'valor') r = cmpNum(parseValor(a.valor), parseValor(b.valor), dir);
      else if (sort === 'dentista') r = cmpText(dentistById.get(a.cdent)?.nome, dentistById.get(b.cdent)?.nome, dir);
      else if (sort === 'paciente') r = cmpText(patientById.get(a.cpac), patientById.get(b.cpac), dir);
      else if (sort === 'servico') {
        const sa = getOrderService(a);
        const sb = getOrderService(b);
        r = cmpText(`${sa?.desc1 ?? ''} ${sa?.desc2 ?? ''}`, `${sb?.desc1 ?? ''} ${sb?.desc2 ?? ''}`, dir);
      } else if (sort === 'obs') {
        const pa = isOrderPending(a) ? 0 : 1;
        const pb = isOrderPending(b) ? 0 : 1;
        r = dir === 'asc' ? pa - pb : pb - pa;
        if (r === 0) r = cmpText(a.obs, b.obs, dir);
      }
      return r || b.id - a.id;
    });
  }

  const slice = matched.slice(offset, offset + pageSize);
  return {
    rows: slice.map(toOrderView),
    total: matched.length,
    totalValorFiltrado,
    mais: offset + pageSize < matched.length,
    page,
    sort,
    dir,
  };
}

export function getDashboardStats() {
  let semEntrega = 0;
  let emAndamento = 0;
  let totalPendentes = 0;
  let faturamentoTotal = 0;
  const anoAtual = String(new Date().getFullYear());
  let pedidosAno = 0;
  let faturamentoAno = 0;

  for (const o of ordersDesc) {
    if (!o.datas) semEntrega++;
    if ((o.obs || '').toUpperCase().includes('ANDAMENTO')) emAndamento++;
    if (isOrderPending(o)) totalPendentes++;
    const v = parseValor(o.valor);
    faturamentoTotal += v;
    const refDate = o.datae || o.datas || '';
    if (refDate.startsWith(anoAtual)) {
      pedidosAno++;
      faturamentoAno += v;
    }
  }

  return {
    totalPedidos: ordersDesc.length,
    ultimoRegistro: maxOrderId,
    dentistasAtivos: dentistById.size,
    pacientesTotal: patientById.size,
    pendentesEntrega: semEntrega,
    emAndamento,
    totalPendentes,
    totalEntregues: Math.max(ordersDesc.length - totalPendentes, 0),
    faturamentoTotal,
    pedidosAno,
    faturamentoAno,
  };
}

export function getOrder(id: number): OrderView | null {
  const o = ordersById.get(id);
  return o ? toOrderView(o) : null;
}

export function getNextOrderId(): number {
  return maxOrderId + 1;
}

export interface SaveOrderInput {
  id?: string;
  datae?: string;
  datas?: string;
  cdent?: string;
  cpac?: string;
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
  pesoGrama?: string;
  pesoPeca?: string;
}

export function saveOrder(input: SaveOrderInput): number {
  // Resolve paciente por codigo numerico (cpac ou paciente sendo so digitos) ou por nome
  const rawCpac = Number((input.cpac ?? '').trim() || 0) || 0;
  const rawPacText = (input.paciente ?? '').trim();
  let pid = 0;

  if (/^\d+$/.test(rawPacText) && patientById.has(Number(rawPacText))) {
    pid = Number(rawPacText);
  } else if (rawCpac > 0 && patientById.has(rawCpac)) {
    const knownName = (patientById.get(rawCpac) ?? '').trim().toUpperCase();
    if (!rawPacText || rawPacText.toUpperCase() === knownName) {
      pid = rawCpac;
    }
  }

  if (pid === 0 && rawPacText) {
    // Suporta formato "3832 · JOAO ALVES" se vier colado
    const prefixMatch = /^(\d+)\s*[·\-–]\s*(.+)$/.exec(rawPacText);
    if (prefixMatch && patientById.has(Number(prefixMatch[1]))) {
      pid = Number(prefixMatch[1]);
    } else {
      const upper = rawPacText.toUpperCase();
      const existingPid = patientIdByName.get(upper);
      if (existingPid !== undefined) {
        pid = existingPid;
      } else {
        maxPatientId += 1;
        pid = maxPatientId;
        patientById.set(pid, upper);
        patientIdByName.set(upper, pid);
        runtimeChanges.patients = runtimeChanges.patients ?? {};
        runtimeChanges.patients[String(pid)] = upper;
      }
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
    canta: normalizeAntagonistId(Number(input.canta || 0) || 0),
    ccera: normalizeWaxId(Number(input.ccera || 0) || 0),
    cmetal: Number(input.cmetal || 0) || 0,
    datas: (input.datas ?? '').trim() || null,
    valor: (input.valor ?? '').trim(),
    obs: (input.obs ?? '').trim(),
    pesoGrama: (input.pesoGrama ?? '').trim(),
    pesoPeca: (input.pesoPeca ?? '').trim(),
  };

  ordersById.set(oid, rec);
  rebuildOrdersDesc();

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

export function markOrderDelivered(id: number): void {
  const o = ordersById.get(id);
  if (!o) return;
  o.datas = new Date().toISOString().slice(0, 10);
  runtimeChanges.orders = runtimeChanges.orders ?? {};
  runtimeChanges.orders[String(id)] = o;
  flushChanges();
}

export function deleteOrder(id: number): void {
  ordersById.delete(id);
  deletedOrdersSet.add(id);
  runtimeChanges.deletedOrders = Array.from(deletedOrdersSet);
  if (runtimeChanges.orders) delete runtimeChanges.orders[String(id)];
  rebuildOrdersDesc();
  flushChanges();
}

export function updateOrderWeights(id: number, pesoGrama: string, pesoPeca: string): void {
  const o = ordersById.get(id);
  if (!o) return;
  o.pesoGrama = pesoGrama.trim();
  o.pesoPeca = pesoPeca.trim();
  runtimeChanges.orders = runtimeChanges.orders ?? {};
  runtimeChanges.orders[String(id)] = o;
  flushChanges();
}

// ---------------------------------------------------------------------------
// Tabelas Tecnicas (E4, E5, E6, E7, E10)
// ---------------------------------------------------------------------------
export function getLookups(includeInactive = false) {
  const colors = Array.from(colorsMap.values())
    .filter((c) => includeInactive || c.ativo)
    .sort((a, b) => a.id - b.id);
  const metals = Array.from(metalsMap.values())
    .filter((m) => includeInactive || m.ativo)
    .sort((a, b) => a.id - b.id);
  const paymentMethods = Array.from(paymentMethodsMap.values())
    .filter((p) => includeInactive || p.ativo)
    .sort((a, b) => a.id - b.id);

  const rawAnt = Array.from(antagonistsMap.values()).sort((a, b) => a.id - b.id);
  const antagonists = includeInactive
    ? rawAnt
    : normalizeUniqueOptions(rawAnt, (a) => a.anta);

  const rawWax = Array.from(waxesMap.values()).sort((a, b) => a.id - b.id);
  const waxes = includeInactive
    ? rawWax
    : normalizeUniqueOptions(rawWax, (w) => w.cera);

  return {
    dentists: getDentists(),
    colors,
    antagonists,
    waxes,
    metals,
    paymentMethods,
  };
}

export function saveLookupItem(
  type: 'cor' | 'metal' | 'forma' | 'anta' | 'cera',
  idInput: string | number | undefined,
  label: string,
  ativo = true
): void {
  const clean = label.trim().toUpperCase();
  if (!clean) return;
  const rawId = String(idInput ?? '').trim();
  const hasId = rawId !== '' && /^\d+$/.test(rawId);

  if (type === 'cor') {
    const id = hasId
      ? Number(rawId)
      : Array.from(colorsMap.keys()).reduce((m, x) => Math.max(m, x), 0) + 1;
    const item: Color = { id, cor: clean, ativo };
    colorsMap.set(id, item);
    runtimeChanges.colors = runtimeChanges.colors ?? {};
    runtimeChanges.colors[String(id)] = item;
  } else if (type === 'metal') {
    const id = hasId
      ? Number(rawId)
      : Array.from(metalsMap.keys()).reduce((m, x) => Math.max(m, x), 0) + 1;
    const item: Metal = { id, desc: clean, ativo };
    metalsMap.set(id, item);
    runtimeChanges.metals = runtimeChanges.metals ?? {};
    runtimeChanges.metals[String(id)] = item;
  } else if (type === 'forma') {
    const id = hasId
      ? Number(rawId)
      : Array.from(paymentMethodsMap.keys()).reduce((m, x) => Math.max(m, x), 0) + 1;
    const item: PaymentMethod = { id, desc: clean, ativo };
    paymentMethodsMap.set(id, item);
    runtimeChanges.paymentMethods = runtimeChanges.paymentMethods ?? {};
    runtimeChanges.paymentMethods[String(id)] = item;
  } else if (type === 'anta') {
    const id = hasId
      ? Number(rawId)
      : Array.from(antagonistsMap.keys()).reduce((m, x) => Math.max(m, x), 0) + 1;
    const item: Antagonist = { id, anta: clean };
    antagonistsMap.set(id, item);
    runtimeChanges.antagonists = runtimeChanges.antagonists ?? {};
    runtimeChanges.antagonists[String(id)] = item;
  } else if (type === 'cera') {
    const id = hasId
      ? Number(rawId)
      : Array.from(waxesMap.keys()).reduce((m, x) => Math.max(m, x), 0) + 1;
    const item: Wax = { id, cera: clean };
    waxesMap.set(id, item);
    runtimeChanges.waxes = runtimeChanges.waxes ?? {};
    runtimeChanges.waxes[String(id)] = item;
  }
  flushChanges();
}

export function toggleLookupActive(type: 'cor' | 'metal' | 'forma', id: number): void {
  if (type === 'cor') {
    const item = colorsMap.get(id);
    if (!item) return;
    item.ativo = !item.ativo;
    runtimeChanges.colors = runtimeChanges.colors ?? {};
    runtimeChanges.colors[String(id)] = item;
  } else if (type === 'metal') {
    const item = metalsMap.get(id);
    if (!item) return;
    item.ativo = !item.ativo;
    runtimeChanges.metals = runtimeChanges.metals ?? {};
    runtimeChanges.metals[String(id)] = item;
  } else if (type === 'forma') {
    const item = paymentMethodsMap.get(id);
    if (!item) return;
    item.ativo = !item.ativo;
    runtimeChanges.paymentMethods = runtimeChanges.paymentMethods ?? {};
    runtimeChanges.paymentMethods[String(id)] = item;
  }
  flushChanges();
}

// ---------------------------------------------------------------------------
// Catalogo de Pecas e Servicos (E3)
// ---------------------------------------------------------------------------
export type ServiceSortKey = 'id' | 'desc1' | 'desc2' | 'usos' | 'valor';

export function listServices(
  q = '',
  page = 1,
  pageSize = 50,
  filtro: 'todos' | 'usados' | 'sem_uso' = 'todos',
  sort: ServiceSortKey = 'id',
  dir: SortDir = 'desc'
): {
  rows: ServiceSummary[];
  total: number;
  mais: boolean;
  summary: {
    totalCatalogo: number;
    comPedidos: number;
    totalUsos: number;
    totalValor: number;
  };
} {
  const statsMap = new Map<number, { count: number; valor: number }>();
  for (const o of ordersDesc) {
    const sid = o.codser > 0 ? o.codser : o.id;
    const cur = statsMap.get(sid) ?? { count: 0, valor: 0 };
    cur.count += 1;
    cur.valor += parseValor(o.valor);
    statsMap.set(sid, cur);
  }

  const qLower = q.trim().toLowerCase();
  const num = /^\d+$/.test(q.trim()) ? Number(q.trim()) : -1;

  const matched: ServiceSummary[] = [];
  let comPedidos = 0;
  let totalUsos = 0;
  let totalValor = 0;

  for (const s of servicesById.values()) {
    const st = statsMap.get(s.id);
    const usosCount = st?.count ?? 0;
    const svcValor = st?.valor ?? 0;
    if (filtro === 'usados' && usosCount === 0) continue;
    if (filtro === 'sem_uso' && usosCount > 0) continue;
    if (
      qLower &&
      s.id !== num &&
      !s.desc1.toLowerCase().includes(qLower) &&
      !s.desc2.toLowerCase().includes(qLower)
    ) {
      continue;
    }
    if (usosCount > 0) comPedidos++;
    totalUsos += usosCount;
    totalValor += svcValor;
    matched.push({
      ...s,
      usosCount,
      totalValor: svcValor,
    });
  }

  matched.sort((a, b) => {
    let r = 0;
    if (sort === 'usos') r = cmpNum(a.usosCount, b.usosCount, dir);
    else if (sort === 'valor') r = cmpNum(a.totalValor, b.totalValor, dir);
    else if (sort === 'desc1') r = cmpText(a.desc1, b.desc1, dir);
    else if (sort === 'desc2') r = cmpText(a.desc2, b.desc2, dir);
    else r = cmpNum(a.id, b.id, dir);
    return r || b.id - a.id;
  });

  const offset = (Math.max(page, 1) - 1) * pageSize;
  return {
    rows: matched.slice(offset, offset + pageSize),
    total: matched.length,
    mais: offset + pageSize < matched.length,
    summary: {
      totalCatalogo: servicesById.size,
      comPedidos,
      totalUsos,
      totalValor,
    },
  };
}

export function getService(id: number): OrderService | null {
  return servicesById.get(id) ?? null;
}

export function saveService(idInput: string | number | undefined, desc1: string, desc2: string): number {
  const rawId = String(idInput ?? '').trim();
  const id = rawId && /^\d+$/.test(rawId) ? Number(rawId) : ++maxServiceId;
  if (id > maxServiceId) maxServiceId = id;
  const svc: OrderService = {
    id,
    desc1: desc1.trim().toUpperCase(),
    desc2: desc2.trim().toUpperCase(),
  };
  servicesById.set(id, svc);
  deletedServicesSet.delete(id);
  runtimeChanges.deletedServices = Array.from(deletedServicesSet);
  runtimeChanges.services = runtimeChanges.services ?? {};
  runtimeChanges.services[String(id)] = svc;
  flushChanges();
  return id;
}

export function deleteService(id: number): void {
  servicesById.delete(id);
  deletedServicesSet.add(id);
  runtimeChanges.deletedServices = Array.from(deletedServicesSet);
  if (runtimeChanges.services) delete runtimeChanges.services[String(id)];
  flushChanges();
}

// ---------------------------------------------------------------------------
// Dentistas (E1)
// ---------------------------------------------------------------------------
export function getDentists(): Dentist[] {
  return Array.from(dentistById.values()).sort((a, b) =>
    a.nome.localeCompare(b.nome, 'pt-BR')
  );
}

export type DentistSortKey = 'id' | 'nome' | 'cidade' | 'pedidos' | 'pendentes' | 'ultimo' | 'faturamento';

export interface DentistFilter {
  q?: string;
  cid?: string;
  status?: 'todos' | 'pendentes' | 'sem_pendentes';
  sort?: DentistSortKey;
  dir?: SortDir;
}

export function listDentistSummaries(filter: DentistFilter = {}): {
  rows: DentistSummary[];
  cidades: string[];
  summary: {
    totalDentistas: number;
    dentistasComPendentes: number;
    totalPedidos: number;
    totalPendentes: number;
    totalFaturado: number;
    totalFaturadoGeral: number;
  };
} {
  const stats = new Map<
    number,
    { count: number; pendentes: number; last: string | null; total: number }
  >();
  let totalFaturadoGeral = 0;
  for (const o of ordersDesc) {
    const val = parseValor(o.valor);
    totalFaturadoGeral += val;
    const cur = stats.get(o.cdent) ?? { count: 0, pendentes: 0, last: null, total: 0 };
    cur.count += 1;
    if (isOrderPending(o)) cur.pendentes += 1;
    cur.total += val;
    const dt = o.datas || o.datae || null;
    if (dt && (!cur.last || dt > cur.last)) cur.last = dt;
    stats.set(o.cdent, cur);
  }

  const cidadesSet = new Set<string>();
  for (const d of dentistById.values()) {
    const cc = canonCity(d.cid).cid;
    if (cc) cidadesSet.add(cc);
  }
  const cidades = Array.from(cidadesSet).sort((a, b) => a.localeCompare(b, 'pt-BR'));

  const qLower = (filter.q ?? '').trim().toLowerCase();
  const num = /^\d+$/.test((filter.q ?? '').trim()) ? Number((filter.q ?? '').trim()) : -1;
  const cidFilter = canonCity(filter.cid).cid;
  const status = filter.status ?? 'todos';
  const sort = filter.sort ?? 'nome';
  const dir = filter.dir ?? 'asc';

  const rows = getDentists()
    .map((d) => {
      const s = stats.get(d.id);
      return {
        ...d,
        totalPedidos: s?.count ?? 0,
        pendentesCount: s?.pendentes ?? 0,
        ultimoPedido: s?.last ?? null,
        totalValor: s?.total ?? 0,
      };
    })
    .filter((d) => {
      if (cidFilter && canonCity(d.cid).cid !== cidFilter) return false;
      if (status === 'pendentes' && d.pendentesCount === 0) return false;
      if (status === 'sem_pendentes' && d.pendentesCount > 0) return false;
      if (!qLower) return true;
      return (
        d.id === num ||
        d.nome.toLowerCase().includes(qLower) ||
        d.cid.toLowerCase().includes(qLower) ||
        d.fone.toLowerCase().includes(qLower) ||
        d.coml.toLowerCase().includes(qLower)
      );
    });

  rows.sort((a, b) => {
    let r = 0;
    if (sort === 'id') r = cmpNum(a.id, b.id, dir);
    else if (sort === 'cidade') r = cmpText(a.cid, b.cid, dir);
    else if (sort === 'pedidos') r = cmpNum(a.totalPedidos, b.totalPedidos, dir);
    else if (sort === 'pendentes') r = cmpNum(a.pendentesCount, b.pendentesCount, dir);
    else if (sort === 'ultimo') r = cmpDate(a.ultimoPedido, b.ultimoPedido, dir);
    else if (sort === 'faturamento') r = cmpNum(a.totalValor, b.totalValor, dir);
    else r = cmpText(a.nome, b.nome, dir);
    return r || ptCollator.compare(a.nome, b.nome) || a.id - b.id;
  });

  let totalPedidos = 0;
  let totalPendentes = 0;
  let dentistasComPendentes = 0;
  let totalFaturado = 0;
  for (const d of rows) {
    totalPedidos += d.totalPedidos;
    totalPendentes += d.pendentesCount;
    if (d.pendentesCount > 0) dentistasComPendentes++;
    totalFaturado += d.totalValor;
  }

  return {
    rows,
    cidades,
    summary: {
      totalDentistas: dentistById.size,
      dentistasComPendentes,
      totalPedidos,
      totalPendentes,
      totalFaturado,
      totalFaturadoGeral,
    },
  };
}

export function getDentist(id: number): Dentist | null {
  return dentistById.get(id) ?? null;
}

export type DentistReportSortKey = 'id' | 'datae' | 'paciente' | 'servico' | 'datas' | 'valor' | 'obs';

export function getDentistReport(
  id: number,
  de = '',
  ate = '',
  q = '',
  status: 'todos' | 'pendentes' | 'entregues' = 'todos',
  sort: DentistReportSortKey = 'id',
  dir: SortDir = 'desc'
): {
  dentist: Dentist | null;
  orders: OrderView[];
  totalValor: number;
  summary: {
    totalOrders: number;
    pendentesCount: number;
    pendentesValor: number;
    entreguesCount: number;
    entreguesValor: number;
  };
} {
  const dentist = dentistById.get(id) ?? null;
  if (!dentist) {
    return {
      dentist: null,
      orders: [],
      totalValor: 0,
      summary: { totalOrders: 0, pendentesCount: 0, pendentesValor: 0, entreguesCount: 0, entreguesValor: 0 },
    };
  }
  const qLower = q.trim().toLowerCase();
  const num = /^\d+$/.test(q.trim()) ? Number(q.trim()) : -1;
  const list: OrderView[] = [];
  let totalValor = 0;
  let pendentesCount = 0;
  let pendentesValor = 0;
  let entreguesCount = 0;
  let entreguesValor = 0;

  for (const o of ordersDesc) {
    if (o.cdent !== id) continue;
    const ref = o.datas || o.datae || '';
    if (de && (!ref || ref < de)) continue;
    if (ate && (!ref || ref > ate)) continue;

    const view = toOrderView(o);
    if (qLower) {
      const hit =
        view.id === num ||
        view.cpac === num ||
        view.paciente.toLowerCase().includes(qLower) ||
        view.servico.toLowerCase().includes(qLower) ||
        view.obs.toLowerCase().includes(qLower);
      if (!hit) continue;
    }

    const v = parseValor(view.valor);
    if (view.pendente) {
      pendentesCount++;
      pendentesValor += v;
    } else {
      entreguesCount++;
      entreguesValor += v;
    }

    if (status === 'pendentes' && !view.pendente) continue;
    if (status === 'entregues' && view.pendente) continue;

    list.push(view);
    totalValor += v;
  }

  if (!(sort === 'id' && dir === 'desc')) {
    list.sort((a, b) => {
      let r = 0;
      if (sort === 'id') r = cmpNum(a.id, b.id, dir);
      else if (sort === 'datae') r = cmpDate(a.datae, b.datae, dir);
      else if (sort === 'datas') r = cmpDate(a.datas, b.datas, dir);
      else if (sort === 'paciente') r = cmpText(a.paciente, b.paciente, dir);
      else if (sort === 'servico') r = cmpText(a.servico, b.servico, dir);
      else if (sort === 'valor') r = cmpNum(parseValor(a.valor), parseValor(b.valor), dir);
      else if (sort === 'obs') {
        const pa = a.pendente ? 0 : 1;
        const pb = b.pendente ? 0 : 1;
        r = dir === 'asc' ? pa - pb : pb - pa;
        if (r === 0) r = cmpText(a.obs, b.obs, dir);
      }
      return r || b.id - a.id;
    });
  }

  return {
    dentist,
    orders: list,
    totalValor,
    summary: {
      totalOrders: pendentesCount + entreguesCount,
      pendentesCount,
      pendentesValor,
      entreguesCount,
      entreguesValor,
    },
  };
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
    cid: canonCity(input.cid, input.uf).cid,
    uf: canonCity(input.cid, input.uf).uf,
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

// ---------------------------------------------------------------------------
// Pacientes (E2)
// ---------------------------------------------------------------------------
export interface PatientSearchItem {
  id: number;
  paciente: string;
}

export function searchPatients(q: string): PatientSearchItem[] {
  const t = q.trim().toUpperCase();
  if (!t) return [];
  const isDigits = /^\d+$/.test(t);
  if (!isDigits && t.length < 2) return [];

  const exactId = isDigits ? Number(t) : -1;
  const results: { item: PatientSearchItem; score: number }[] = [];

  for (const [id, name] of patientById.entries()) {
    const upperName = name.toUpperCase();
    if (isDigits) {
      if (id === exactId) {
        results.push({ item: { id, paciente: name }, score: 0 });
      } else if (String(id).startsWith(t)) {
        results.push({ item: { id, paciente: name }, score: 1 });
      } else if (upperName.includes(t)) {
        results.push({ item: { id, paciente: name }, score: 2 });
      }
    } else if (upperName.includes(t)) {
      const starts = upperName.startsWith(t) ? 0 : 1;
      results.push({ item: { id, paciente: name }, score: starts });
    }
  }

  results.sort((a, b) => {
    if (a.score !== b.score) return a.score - b.score;
    return a.item.paciente.localeCompare(b.item.paciente, 'pt-BR');
  });

  return results.slice(0, 20).map((x) => x.item);
}

export function getPatient(id: number): Patient | null {
  const nome = patientById.get(id);
  return nome !== undefined ? { id, paciente: nome } : null;
}

export type PatientSortKey = 'id' | 'paciente' | 'pedidos' | 'valor' | 'ultimo';

export function listPatients(
  q = '',
  page = 1,
  pageSize = 50,
  filtro: 'todos' | 'com_pedidos' | 'sem_pedidos' = 'todos',
  sort: PatientSortKey = 'id',
  dir: SortDir = 'desc'
): {
  rows: PatientSummary[];
  total: number;
  mais: boolean;
  summary: {
    totalCadastro: number;
    comPedidos: number;
    semPedidos: number;
    totalPedidos: number;
    totalFaturado: number;
  };
} {
  const counts = new Map<number, { count: number; valor: number; last: string | null }>();
  for (const o of ordersDesc) {
    if (!o.cpac) continue;
    const cur = counts.get(o.cpac) ?? { count: 0, valor: 0, last: null };
    cur.count += 1;
    cur.valor += parseValor(o.valor);
    const dt = o.datas || o.datae || null;
    if (dt && (!cur.last || dt > cur.last)) cur.last = dt;
    counts.set(o.cpac, cur);
  }

  const qLower = q.trim().toLowerCase();
  const isDigits = /^\d+$/.test(q.trim());
  const num = isDigits ? Number(q.trim()) : -1;

  const all: PatientSummary[] = [];
  let comPedidos = 0;
  let semPedidos = 0;
  let totalPedidos = 0;
  let totalFaturado = 0;

  for (const [id, paciente] of patientById.entries()) {
    const s = counts.get(id);
    const pacPedidos = s?.count ?? 0;
    const pacValor = s?.valor ?? 0;
    if (pacPedidos > 0) comPedidos++;
    else semPedidos++;

    if (filtro === 'com_pedidos' && pacPedidos === 0) continue;
    if (filtro === 'sem_pedidos' && pacPedidos > 0) continue;

    if (qLower) {
      const matchId = isDigits && (id === num || String(id).startsWith(qLower));
      const matchName = paciente.toLowerCase().includes(qLower);
      if (!matchId && !matchName) continue;
    }

    totalPedidos += pacPedidos;
    totalFaturado += pacValor;
    all.push({
      id,
      paciente,
      totalPedidos: pacPedidos,
      totalValor: pacValor,
      ultimoPedido: s?.last ?? null,
    });
  }

  all.sort((a, b) => {
    let r = 0;
    if (sort === 'paciente') r = cmpText(a.paciente, b.paciente, dir);
    else if (sort === 'pedidos') r = cmpNum(a.totalPedidos, b.totalPedidos, dir);
    else if (sort === 'valor') r = cmpNum(a.totalValor, b.totalValor, dir);
    else if (sort === 'ultimo') r = cmpDate(a.ultimoPedido, b.ultimoPedido, dir);
    else r = cmpNum(a.id, b.id, dir);
    return r || b.id - a.id;
  });

  const offset = (Math.max(page, 1) - 1) * pageSize;
  return {
    rows: all.slice(offset, offset + pageSize),
    total: all.length,
    mais: offset + pageSize < all.length,
    summary: {
      totalCadastro: patientById.size,
      comPedidos,
      semPedidos,
      totalPedidos,
      totalFaturado,
    },
  };
}

export function savePatient(idInput: string | number | undefined, nomeInput: string): number {
  const nome = nomeInput.trim().toUpperCase();
  if (!nome) return 0;
  const rawId = String(idInput ?? '').trim();
  const id = rawId && /^\d+$/.test(rawId) ? Number(rawId) : ++maxPatientId;
  patientById.set(id, nome);
  patientIdByName.set(nome, id);
  deletedPatientsSet.delete(id);
  runtimeChanges.deletedPatients = Array.from(deletedPatientsSet);
  runtimeChanges.patients = runtimeChanges.patients ?? {};
  runtimeChanges.patients[String(id)] = nome;
  flushChanges();
  return id;
}

export function deletePatient(id: number): void {
  const old = patientById.get(id);
  patientById.delete(id);
  if (old) patientIdByName.delete(old.toUpperCase());
  deletedPatientsSet.add(id);
  runtimeChanges.deletedPatients = Array.from(deletedPatientsSet);
  if (runtimeChanges.patients) delete runtimeChanges.patients[String(id)];
  flushChanges();
}

// ---------------------------------------------------------------------------
// Financeiro: Contas a Receber (E9) + Livro Caixa (E17)
// ---------------------------------------------------------------------------
export type ReceivableSortKey = 'id' | 'venc' | 'cliente' | 'forma' | 'ref' | 'valor' | 'status';

export interface ReceivableFilter {
  status?: 'todos' | 'abertos' | 'pagos' | 'vencidos';
  ccli?: number;
  cfor?: number;
  de?: string;
  ate?: string;
  sort?: ReceivableSortKey;
  dir?: SortDir;
  q?: string;
  hoje?: string;
}

export function listReceivables(filter: ReceivableFilter = {}): Receivable[] {
  const qLower = (filter.q ?? '').trim().toLowerCase();
  const status = filter.status ?? 'todos';
  const ccli = filter.ccli || 0;
  const cfor = filter.cfor || 0;
  const de = (filter.de ?? '').trim();
  const ate = (filter.ate ?? '').trim();
  const sort = filter.sort ?? 'id';
  const dir = filter.dir ?? 'desc';
  const hoje = filter.hoje || new Date().toISOString().slice(0, 10);

  const list = Array.from(receivablesMap.values())
    .filter((r) => {
      if (status === 'abertos' && r.datapg) return false;
      if (status === 'pagos' && !r.datapg) return false;
      if (status === 'vencidos' && (r.datapg || !r.venc || r.venc >= hoje)) return false;
      if (ccli && r.ccli !== ccli) return false;
      if (cfor && r.cfor !== cfor) return false;
      const refVenc = r.venc || r.data || '';
      if (de && (!refVenc || refVenc < de)) return false;
      if (ate && (!refVenc || refVenc > ate)) return false;
      if (qLower) {
        const cli = (dentistById.get(r.ccli)?.nome ?? '').toLowerCase();
        const forma = (paymentMethodsMap.get(r.cfor)?.desc ?? '').toLowerCase();
        if (
          !String(r.id).includes(qLower) &&
          !cli.includes(qLower) &&
          !forma.includes(qLower) &&
          !r.ref.toLowerCase().includes(qLower)
        ) {
          return false;
        }
      }
      return true;
    })
    .map((r) => ({
      ...r,
      cliente: dentistById.get(r.ccli)?.nome ?? '',
      forma: paymentMethodsMap.get(r.cfor)?.desc ?? '',
    }));

  const statusRank = (r: Receivable): number => {
    if (r.datapg) return 2;
    if (r.venc && r.venc < hoje) return 0;
    return 1;
  };

  list.sort((a, b) => {
    let r = 0;
    if (sort === 'venc') r = cmpDate(a.venc, b.venc, dir);
    else if (sort === 'cliente') r = cmpText(a.cliente, b.cliente, dir);
    else if (sort === 'forma') r = cmpText(a.forma, b.forma, dir);
    else if (sort === 'ref') r = cmpText(a.ref, b.ref, dir);
    else if (sort === 'valor') r = cmpNum(parseValor(a.valorl || a.valorv), parseValor(b.valorl || b.valorv), dir);
    else if (sort === 'status') {
      r = cmpNum(statusRank(a), statusRank(b), dir);
      if (r === 0) r = cmpDate(a.datapg || a.venc, b.datapg || b.venc, dir);
    } else {
      r = cmpNum(a.id, b.id, dir);
    }
    return r || b.id - a.id;
  });
  return list;
}

export function getReceivable(id: number): Receivable | null {
  const r = receivablesMap.get(id);
  if (!r) return null;
  return {
    ...r,
    cliente: dentistById.get(r.ccli)?.nome ?? '',
    forma: paymentMethodsMap.get(r.cfor)?.desc ?? '',
  };
}

export function saveReceivable(input: {
  id?: string;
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
  const rawId = (input.id ?? '').trim();
  const id = rawId && /^\d+$/.test(rawId) ? Number(rawId) : ++maxReceivableId;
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

export function deleteReceivable(id: number): void {
  receivablesMap.delete(id);
  deletedReceivablesSet.add(id);
  runtimeChanges.deletedReceivables = Array.from(deletedReceivablesSet);
  if (runtimeChanges.receivables) delete runtimeChanges.receivables[String(id)];
  flushChanges();
}

export type LedgerSortKey = 'id' | 'data' | 'cod' | 'desc1' | 'valor';

export function listLedger(
  codFilter = 0,
  q = '',
  de = '',
  ate = '',
  sort: LedgerSortKey = 'id',
  dir: SortDir = 'desc'
): {
  entries: LedgerEntry[];
  totalEntradas: number;
  totalSaidas: number;
  saldo: number;
  countEntradas: number;
  countSaidas: number;
} {
  const qLower = q.trim().toLowerCase();
  const entries = Array.from(ledgerMap.values())
    .filter((e) => {
      if (codFilter && e.cod !== codFilter) return false;
      if (de && (!e.data || e.data < de)) return false;
      if (ate && (!e.data || e.data > ate)) return false;
      if (qLower) {
        if (
          !String(e.id).includes(qLower) &&
          !e.desc1.toLowerCase().includes(qLower) &&
          !e.desc2.toLowerCase().includes(qLower)
        ) {
          return false;
        }
      }
      return true;
    });

  entries.sort((a, b) => {
    let r = 0;
    if (sort === 'data') r = cmpDate(a.data, b.data, dir);
    else if (sort === 'cod') r = cmpNum(a.cod, b.cod, dir);
    else if (sort === 'desc1') r = cmpText(a.desc1, b.desc1, dir);
    else if (sort === 'valor') r = cmpNum(a.valor, b.valor, dir);
    else r = cmpNum(a.id, b.id, dir);
    return r || b.id - a.id;
  });

  let totalEntradas = 0;
  let totalSaidas = 0;
  let countEntradas = 0;
  let countSaidas = 0;
  for (const e of entries) {
    if (e.cod === 1) {
      totalEntradas += e.valor;
      countEntradas++;
    } else {
      totalSaidas += e.valor;
      countSaidas++;
    }
  }

  return {
    entries,
    totalEntradas,
    totalSaidas,
    saldo: totalEntradas - totalSaidas,
    countEntradas,
    countSaidas,
  };
}

export function getLedgerEntry(id: number): LedgerEntry | null {
  return ledgerMap.get(id) ?? null;
}

export function saveLedgerEntry(input: {
  id?: string;
  data?: string;
  desc1?: string;
  desc2?: string;
  valor?: string;
  cod?: string;
}): number {
  const rawId = (input.id ?? '').trim();
  const id = rawId && /^\d+$/.test(rawId) ? Number(rawId) : ++maxLedgerId;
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

export function deleteLedgerEntry(id: number): void {
  ledgerMap.delete(id);
  deletedLedgerSet.add(id);
  runtimeChanges.deletedLedger = Array.from(deletedLedgerSet);
  if (runtimeChanges.ledger) delete runtimeChanges.ledger[String(id)];
  flushChanges();
}

// ---------------------------------------------------------------------------
// Agenda (E20), Telefones (E22) e Ceramica (E23)
// ---------------------------------------------------------------------------
export type AgendaSortKey = 'id' | 'data' | 'hora' | 'desc1';

export function listAgenda(
  q = '',
  de = '',
  ate = '',
  sort: AgendaSortKey = 'id',
  dir: SortDir = 'desc'
): AgendaItem[] {
  const qLower = q.trim().toLowerCase();
  return Array.from(agendaMap.values())
    .filter((a) => {
      if (de && (!a.data || a.data < de)) return false;
      if (ate && (!a.data || a.data > ate)) return false;
      if (qLower) {
        const text = `${a.desc1} ${a.desc2} ${a.desc3}`.toLowerCase();
        if (!text.includes(qLower)) return false;
      }
      return true;
    })
    .sort((a, b) => {
      let r = 0;
      if (sort === 'data') r = cmpDate(a.data, b.data, dir);
      else if (sort === 'hora') r = cmpNum(a.hora || 0, b.hora || 0, dir);
      else if (sort === 'desc1') r = cmpText(a.desc1, b.desc1, dir);
      else r = cmpNum(a.id, b.id, dir);
      return r || b.id - a.id;
    });
}

export function getAgendaItem(id: number): AgendaItem | null {
  return agendaMap.get(id) ?? null;
}

export function saveAgendaItem(input: {
  id?: string;
  data?: string;
  hora?: string;
  desc1?: string;
  desc2?: string;
  desc3?: string;
}): number {
  const rawId = (input.id ?? '').trim();
  const id = rawId && /^\d+$/.test(rawId) ? Number(rawId) : ++maxAgendaId;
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
  deletedAgendaSet.add(id);
  runtimeChanges.deletedAgenda = Array.from(deletedAgendaSet);
  if (runtimeChanges.agenda) delete runtimeChanges.agenda[String(id)];
  flushChanges();
}

export function getContact(id: number): Contact | null {
  return contactsMap.get(id) ?? null;
}

export function getContactCities(): string[] {
  const set = new Set<string>();
  for (const c of contactsMap.values()) {
    const cc = canonCity(c.cid).cid;
    if (cc) set.add(cc);
  }
  return Array.from(set).sort((a, b) => a.localeCompare(b, 'pt-BR'));
}

export type ContactSortKey = 'nome' | 'cid' | 'obs';

export function listContacts(
  q = '',
  cid = '',
  onlyCel = false,
  sort: ContactSortKey = 'nome',
  dir: SortDir = 'asc'
): Contact[] {
  const qLower = q.trim().toLowerCase();
  const cidUpper = canonCity(cid).cid;
  return Array.from(contactsMap.values())
    .filter((c) => {
      if (cidUpper && canonCity(c.cid).cid !== cidUpper) return false;
      if (onlyCel && !c.fonece.trim()) return false;
      if (!qLower) return true;
      return (
        c.nome.toLowerCase().includes(qLower) ||
        c.cid.toLowerCase().includes(qLower) ||
        c.foner.toLowerCase().includes(qLower) ||
        c.fonec.toLowerCase().includes(qLower) ||
        c.fonece.toLowerCase().includes(qLower) ||
        c.fonerc.toLowerCase().includes(qLower) ||
        c.obs.toLowerCase().includes(qLower)
      );
    })
    .sort((a, b) => {
      let r = 0;
      if (sort === 'cid') r = cmpText(a.cid, b.cid, dir);
      else if (sort === 'obs') r = cmpText(a.obs, b.obs, dir);
      else r = cmpText(a.nome, b.nome, dir);
      return r || ptCollator.compare(a.nome, b.nome) || a.id - b.id;
    });
}

export function saveContact(input: Partial<Contact> & { id?: string | number }): number {
  const rawId = String(input.id ?? '').trim();
  const existing = rawId && /^\d+$/.test(rawId) ? contactsMap.get(Number(rawId)) : undefined;
  const id = existing ? existing.id : (rawId && /^\d+$/.test(rawId) ? Number(rawId) : ++maxContactId);
  const rec: Contact = {
    id,
    nome: (input.nome ?? existing?.nome ?? '').trim().toUpperCase(),
    end: (input.end !== undefined ? input.end : (existing?.end ?? '')).trim().toUpperCase(),
    bairro: (input.bairro !== undefined ? input.bairro : (existing?.bairro ?? '')).trim().toUpperCase(),
    cep1: (input.cep1 !== undefined ? input.cep1 : (existing?.cep1 ?? '')).trim(),
    cep2: (input.cep2 !== undefined ? input.cep2 : (existing?.cep2 ?? '')).trim(),
    cid: canonCity(input.cid !== undefined ? input.cid : existing?.cid, input.uf !== undefined ? input.uf : existing?.uf).cid,
    uf: canonCity(input.cid !== undefined ? input.cid : existing?.cid, input.uf !== undefined ? input.uf : existing?.uf).uf,
    foner: (input.foner !== undefined ? input.foner : (existing?.foner ?? '')).trim(),
    fonec: (input.fonec !== undefined ? input.fonec : (existing?.fonec ?? '')).trim(),
    fonece: (input.fonece !== undefined ? input.fonece : (existing?.fonece ?? '')).trim(),
    fonerc: (input.fonerc !== undefined ? input.fonerc : (existing?.fonerc ?? '')).trim(),
    obs: (input.obs !== undefined ? input.obs : (existing?.obs ?? '')).trim().toUpperCase(),
  };
  contactsMap.set(id, rec);
  runtimeChanges.contacts = runtimeChanges.contacts ?? {};
  runtimeChanges.contacts[String(id)] = rec;
  flushChanges();
  return id;
}

export function deleteContact(id: number): void {
  contactsMap.delete(id);
  deletedContactsSet.add(id);
  runtimeChanges.deletedContacts = Array.from(deletedContactsSet);
  if (runtimeChanges.contacts) delete runtimeChanges.contacts[String(id)];
  flushChanges();
}

export type CeramicSortKey = 'id' | 'reg' | 'dentista' | 'paciente' | 'cor' | 'desc1';

export function listCeramics(
  q = '',
  cdent = 0,
  ccor = 0,
  sort: CeramicSortKey = 'id',
  dir: SortDir = 'desc'
): CeramicFiring[] {
  const qLower = q.trim().toLowerCase();
  return Array.from(ceramicsMap.values())
    .map((e) => ({
      ...e,
      dentista: dentistById.get(e.cdent)?.nome ?? '',
      paciente: patientById.get(e.cpac) ?? '',
      cor: e.ccor > 0 ? (colorsMap.get(e.ccor)?.cor ?? '') : '',
    }))
    .filter((e) => {
      if (cdent && e.cdent !== cdent) return false;
      if (ccor && e.ccor !== ccor) return false;
      if (!qLower) return true;
      return (
        String(e.reg).includes(qLower) ||
        e.dentista.toLowerCase().includes(qLower) ||
        e.paciente.toLowerCase().includes(qLower) ||
        e.cor.toLowerCase().includes(qLower) ||
        `${e.desc1} ${e.desc2} ${e.desc3} ${e.desc4}`.toLowerCase().includes(qLower)
      );
    })
    .sort((a, b) => {
      let r = 0;
      if (sort === 'reg') r = cmpNum(a.reg, b.reg, dir);
      else if (sort === 'dentista') r = cmpText(a.dentista, b.dentista, dir);
      else if (sort === 'paciente') r = cmpText(a.paciente, b.paciente, dir);
      else if (sort === 'cor') r = cmpText(a.cor, b.cor, dir);
      else if (sort === 'desc1') r = cmpText(a.desc1, b.desc1, dir);
      else r = cmpNum(a.id, b.id, dir);
      return r || b.id - a.id;
    });
}

export function getCeramic(id: number): CeramicFiring | null {
  const item = ceramicsMap.get(id);
  if (!item) return null;
  return {
    ...item,
    dentista: dentistById.get(item.cdent)?.nome ?? '',
    paciente: patientById.get(item.cpac) ?? '',
    cor: item.ccor > 0 ? (colorsMap.get(item.ccor)?.cor ?? '') : '',
  };
}

export function saveCeramic(input: {
  id?: string;
  reg?: string;
  cdent?: string;
  paciente?: string;
  ccor?: string;
  desc1?: string;
  desc2?: string;
  desc3?: string;
  desc4?: string;
}): number {
  const rawId = (input.id ?? '').trim();
  const id = rawId && /^\d+$/.test(rawId) ? Number(rawId) : ++maxCeramicId;
  const nomePac = (input.paciente ?? '').trim().toUpperCase();
  const cpac = /^\d+$/.test(nomePac) && patientById.has(Number(nomePac))
    ? Number(nomePac)
    : nomePac
      ? (patientIdByName.get(nomePac) ?? 0)
      : 0;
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

export function deleteCeramic(id: number): void {
  ceramicsMap.delete(id);
  deletedCeramicsSet.add(id);
  runtimeChanges.deletedCeramics = Array.from(deletedCeramicsSet);
  if (runtimeChanges.ceramics) delete runtimeChanges.ceramics[String(id)];
  flushChanges();
}

export function getLabConfig(): LabViewConfig {
  const saved = runtimeChanges.labConfig;
  const nome = (saved?.nome ?? '').trim() || DEFAULT_LAB_CONFIG.nome;
  const endereco = (saved?.endereco ?? '').trim();
  const cidadeUf = (saved?.cidadeUf ?? '').trim();
  const telefone = (saved?.telefone ?? '').trim();

  const useDefaults = !saved;
  const effEnd = useDefaults ? DEFAULT_LAB_CONFIG.endereco : endereco;
  const effCid = useDefaults ? DEFAULT_LAB_CONFIG.cidadeUf : cidadeUf;
  const effTel = useDefaults ? DEFAULT_LAB_CONFIG.telefone : telefone;

  const resumoParts = [effEnd, effCid].filter(Boolean);
  const completaParts = [effEnd, effCid, effTel].filter(Boolean);

  return {
    nome,
    endereco: effEnd,
    cidadeUf: effCid,
    telefone: effTel,
    linhaResumo: resumoParts.join(' · ') || 'Endereço não configurado',
    linhaCompleta: completaParts.join(' · '),
    logoUrl: getLogoVersion() ? `/lab/logo?v=${getLogoVersion()}` : '',
  };
}

/* ----- Logotipo do laboratório (PNG guardado em data/logo.png) ----- */
export const LOGO_MAX_BYTES = 2 * 1024 * 1024;
const LOGO_MAX_PIXELS = 25_000_000;
const PNG_SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
const logoPath = path.join(dataDir, 'logo.png');

export function getLogoVersion(): string {
  try {
    return String(Math.floor(fs.statSync(logoPath).mtimeMs));
  } catch {
    return '';
  }
}

export function getLogoBuffer(): Buffer | null {
  try {
    return fs.readFileSync(logoPath);
  } catch {
    return null;
  }
}

const CRC_TABLE = (() => {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n += 1) {
    let c = n;
    for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    t[n] = c >>> 0;
  }
  return t;
})();

function crc32(buf: Buffer): number {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i += 1) c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

/** Confere a estrutura inteira do PNG: blocos completos, CRC de cada um, IHDR primeiro, IDAT e IEND. */
function pngEstruturaValida(buf: Buffer): boolean {
  let pos = 8;
  let primeiro = true;
  let temIdat = false;
  while (pos + 12 <= buf.length) {
    const len = buf.readUInt32BE(pos);
    const end = pos + 12 + len;
    if (end > buf.length) return false;
    const tipo = buf.toString('latin1', pos + 4, pos + 8);
    if (primeiro && tipo !== 'IHDR') return false;
    primeiro = false;
    if (crc32(buf.subarray(pos + 4, pos + 8 + len)) !== buf.readUInt32BE(pos + 8 + len)) return false;
    if (tipo === 'IDAT') temIdat = true;
    if (tipo === 'IEND') return temIdat;
    pos = end;
  }
  return false;
}

/** Retorna a mensagem de erro (em português) ou null se o PNG é válido. */
export function validateLogoPng(buf: Buffer): string | null {
  if (!buf || buf.length === 0) return 'Escolha um arquivo .png antes de enviar.';
  if (buf.length > LOGO_MAX_BYTES) return 'A imagem é grande demais (limite de 2 MB).';
  if (buf.length < 33 || !buf.subarray(0, 8).equals(PNG_SIGNATURE)) {
    return 'Esse arquivo não é um PNG. Envie uma imagem no formato .png.';
  }
  const width = buf.readUInt32BE(16);
  const height = buf.readUInt32BE(20);
  if (width < 1 || height < 1 || width * height > LOGO_MAX_PIXELS) {
    return 'Não consegui abrir essa imagem. Exporte o PNG de novo e tente outra vez.';
  }
  if (!pngEstruturaValida(buf)) {
    return 'Não consegui abrir essa imagem. Exporte o PNG de novo e tente outra vez.';
  }
  return null;
}

export function saveLogo(buf: Buffer): void {
  fs.mkdirSync(dataDir, { recursive: true });
  fs.writeFileSync(logoPath, buf);
}

export function deleteLogo(): void {
  try {
    fs.unlinkSync(logoPath);
  } catch {
    /* ja nao existia */
  }
}

export function saveLabConfig(input: Partial<LabConfig>): LabViewConfig {
  const nome = (input.nome ?? '').trim() || DEFAULT_LAB_CONFIG.nome;
  const endereco = (input.endereco ?? '').trim();
  const cidadeUf = (input.cidadeUf ?? '').trim();
  const telefone = (input.telefone ?? '').trim();
  runtimeChanges.labConfig = { nome, endereco, cidadeUf, telefone };
  flushChanges();
  return getLabConfig();
}
