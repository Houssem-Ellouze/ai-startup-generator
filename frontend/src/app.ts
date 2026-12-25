import { Component, OnDestroy, inject } from '@angular/core';
import { KeyValuePipe } from '@angular/common';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';

interface Project { id: number; title: string; idea: string }
interface Gen { type: string; status: string; content: any; error: string | null }

@Component({ selector: 'app-root', imports: [FormsModule, KeyValuePipe], templateUrl: './app.html' })
export class App implements OnDestroy {
  http = inject(HttpClient);
  logged = !!sessionStorage.getItem('token');
  email = ''; password = ''; title = ''; idea = ''; message = '';
  projects: Project[] = [];
  current?: Project;
  gens: Gen[] = [];
  editing = ''; draft = '';
  sections = [
    { type: 'idea', label: 'Analyse et SWOT' },
    { type: 'canvas', label: 'Business Model Canvas' },
    { type: 'roadmap', label: 'Roadmap' },
  ];
  original = () => 0;
  timer = setInterval(() => {
    if (this.gens.some(g => g.status === 'pending')) this.refresh();
  }, 2500);

  constructor() { if (this.logged) this.load(); }
  ngOnDestroy() { clearInterval(this.timer); }

  fail = (e: HttpErrorResponse) => {
    if (e.status === 401 && this.logged) this.logout();
    this.message = typeof e.error?.detail === 'string' ? e.error.detail : 'Requête refusée. Vérifiez les champs.';
  };

  sign(mode: 'login' | 'register') {
    this.message = '';
    this.http.post<{ token: string }>(`/api/auth/${mode}`, { email: this.email, password: this.password })
      .subscribe({ next: r => { sessionStorage.setItem('token', r.token); this.logged = true; this.password = ''; this.load(); }, error: this.fail });
  }
  logout() { sessionStorage.clear(); this.logged = false; this.current = undefined; this.gens = []; this.projects = []; }
  load() { this.http.get<Project[]>('/api/projects').subscribe({ next: p => this.projects = p, error: this.fail }); }
  create() {
    this.message = '';
    this.http.post<Project>('/api/projects', { title: this.title, idea: this.idea })
      .subscribe({ next: p => { this.title = this.idea = ''; this.projects.unshift(p); this.open(p); }, error: this.fail });
  }
  open(p: Project) { this.current = p; this.gens = []; this.editing = ''; this.message = ''; this.refresh(); }
  refresh() {
    const id = this.current?.id;
    if (!id) return;
    this.http.get<Gen[]>(`/api/projects/${id}/generations`)
      .subscribe({ next: g => { if (this.current?.id === id) this.gens = g; }, error: this.fail });
  }
  gen(type: string) { return this.gens.find(g => g.type === type); }
  generate(type: string) {
    this.message = '';
    this.http.post(`/api/projects/${this.current!.id}/generations/${type}`, {})
      .subscribe({ next: () => this.refresh(), error: this.fail });
  }
  edit(g: Gen) { this.editing = g.type; this.draft = JSON.stringify(g.content, null, 2); }
  save() {
    let body: object;
    try { body = JSON.parse(this.draft); } catch { this.message = 'JSON invalide.'; return; }
    this.http.put(`/api/projects/${this.current!.id}/generations/${this.editing}`, body)
      .subscribe({ next: () => { this.editing = ''; this.message = ''; this.refresh(); }, error: this.fail });
  }
  pdf() {
    this.http.get(`/api/projects/${this.current!.id}/pdf`, { responseType: 'blob' }).subscribe({ next: b => {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(b); a.download = 'rapport.pdf'; a.click();
      URL.revokeObjectURL(a.href);
    }, error: this.fail });
  }
  label(key: unknown) { return String(key).replaceAll('_', ' '); }
  isList(v: unknown): v is any[] { return Array.isArray(v); }
}
