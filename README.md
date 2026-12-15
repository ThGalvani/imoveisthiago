# Radar de Aluguel SC — MVP

MVP inicial para monitorar apartamentos para aluguel em São José e Palhoça/SC.

## Critérios iniciais
- Aluguel + condomínio: até R$ 4.000 (IPTU fora do teto)
- Apartamento, 2+ quartos, 1+ vaga
- Mobiliado é preferência, não requisito
- São José e Palhoça/SC

## O que já está incluído
- Dashboard web estático com filtros, favoritos e ordenação
- SQL para tabelas, políticas RLS e dados de busca inicial no Supabase
- Coletor genérico de feeds RSS/Atom autorizados
- Importação manual CSV como fallback
- GitHub Actions agendado de hora em hora
- Deduplicação por URL normalizada e histórico básico de preço

## Limitação deliberada do primeiro MVP
OLX, VivaReal, QuintoAndar e outros portais não são automaticamente conectados por este pacote. Cada portal exige verificar disponibilidade de API/feed e seus termos. O coletor aceita feeds RSS/Atom que você tenha autorização para consultar. Não há scraping que contorne login, CAPTCHA, bloqueio ou controles técnicos.

## Configuração
1. Crie um projeto gratuito no Supabase.
2. No SQL Editor, execute `supabase/schema.sql`.
3. Em Project Settings > API, copie Project URL e anon/public key.
4. Abra `index.html`, informe URL e anon key na tela de configuração. A chave anon é pública por desenho; RLS protege os dados.
5. No GitHub, crie um repositório para estes arquivos.
6. Em Settings > Secrets and variables > Actions, crie:
   - `SUPABASE_URL`
   - `SUPABASE_SERVICE_ROLE_KEY` (somente no GitHub Actions; nunca no frontend)
7. Em `feeds.json`, adicione feeds RSS/Atom permitidos.
8. Habilite Actions. Workflow executa no minuto 17 de cada hora (UTC).

## Importante sobre custo e agendamento
GitHub Actions e Supabase têm cotas e políticas de plano gratuito que podem mudar. Agendamento do GitHub Actions não é SLA: pode atrasar, e repositórios privados consomem minutos da cota. Verifique os limites atuais da sua conta. O Supabase Free pode pausar projetos inativos.

## CSV de importação
Colunas recomendadas:
`source,title,url,city,neighborhood,rent,condo,iptu,bedrooms,bathrooms,parking,area_m2,furnished,description,image_url,posted_at`

Valores monetários em reais (ex.: `2500`); furnished como `true/false`.
