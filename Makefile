.PHONY: release-gate sync-stg-config verify-2c-a1 dev dev-sync-backend-images dev-docker-infra dev-down dev-build dev-reinstall-deps dev-preflight dev-health verify-domain-apis verify-wave-a-sessions switch-cutover-domain signoff-start check-cutover-env check-entrypoint-paths sync-dev-config sync-dev-db-password db-init db-init-dev db-shell shell-redis k3s-install-remote k3s-install-remote-run k3s-verify-remote k3s-fetch-kubeconfig k3s-install-metrics-remote k3s-install-observability-remote k3s-install-argocd k3s-verify-argocd k3s-install-cicd-stack k3s-verify-cicd-stack k3s-install-bifrost-stg k3s-verify-bifrost-stg k3s-install-gitea-persistent k3s-deliver-stg k3s-install-ci-frontend-git k3s-verify-ci-frontend-git k3s-install-ci-frontend-build k3s-verify-ci-frontend-build k3s-install-ci-deliver-stg k3s-verify-ci-deliver-stg k3s-install-phase-b-stg k3s-verify-phase-b-stg k3s-verify-phase-b-stg-v2 k3s-apply-cicd-platform-pipeline k3s-join-agent-remote clean docs docs-build sync-flex-tokens check-agent-parity check-code-health check-overlay-configs check-pg-wait check-ui-revision check-trade-gateway-routes check-http-metrics-coverage check-daemon-liveness k3s-install-ci-triggers k3s-verify-ci-triggers k3s-install-ci-webhooks

COMPOSE_DEV    = docker compose -f docker-compose.dev.yml

# ── Production (K3s) ──────────────────────────────────────────────────────────
# Production runs on K3s (bifrost-prod, Argo + the deliver pipelines). The docker-compose
# "prod" stack and its targets were retired 2026-10-02 (debt TD-33): it started an
# unguarded daemon and account-sync against the dev DB and proxied to services that no
# longer exist. Local development keeps the dev stack (make dev).

release-gate:
	@chmod +x scripts/release_gate.sh
	@./scripts/release_gate.sh

# C4 — Ops executor K8s-only gate (legacy name verify-2c-a1 retained for Makefile compatibility).
verify-2c-a1:
	@chmod +x scripts/verify_2c_a1_control_plane.sh
	@./scripts/verify_2c_a1_control_plane.sh

sync-prod-k8s-config:
	@chmod +x scripts/sync_prod_k8s_config.sh
	@./scripts/sync_prod_k8s_config.sh

# ── Development ───────────────────────────────────────────────────────────────

ensure-env:
	@test -f .env || (cp .env.example .env && echo "Created .env from .env.example — review POSTGRES_* / REDIS_* before prod.")

sync-dev-config:
	@chmod +x scripts/sync_dev_config.sh
	@./scripts/sync_dev_config.sh

# Default dev: app containers only; PG/Redis from .env → config.dev.yaml (CNPG / NodePort / brew).
dev: ensure-env sync-dev-config
	$(COMPOSE_DEV) up -d
	@echo "Dev stack starting (CNPG/host PG+Redis). Run: make dev-health"

# Optional isolated empty PG+Redis in Docker (CI / first-time schema only).
dev-docker-infra: ensure-env sync-dev-config
	$(COMPOSE_DEV) --profile docker-infra up -d postgres redis
	$(COMPOSE_DEV) up -d
	@echo "Dev stack with docker-infra PG+Redis. Run: make dev-health"

dev-attach: ensure-env sync-dev-config
	$(COMPOSE_DEV) up

dev-down:
	$(COMPOSE_DEV) --profile docker-infra down

dev-build: ensure-env
	$(COMPOSE_DEV) build

# Force editable reinstall on next container start (e.g. after pyproject dependency change).
dev-reinstall-deps:
	$(COMPOSE_DEV) down || true
	docker volume rm bifrost-trade-infra_dev-install-state 2>/dev/null || true
	@echo "Cleared dev-install-state volume. Run: make dev"

dev-logs:
	$(COMPOSE_DEV) logs -f

dev-health:
	@chmod +x scripts/check_dev_stack.sh
	@./scripts/check_dev_stack.sh

# DEV's backend :dev tags catch up with STG (worker + the four DEV APIs). The worker has no
# DEV-only build, so after TD-34 this is how DEV gets a new worker. RESTART=1 then restarts
# only the DEV deployments whose pods do not run the current :dev.
dev-sync-backend-images:
	@./scripts/registry/dev-sync-backend-images.sh

verify-ops-auth:
	@chmod +x scripts/verify_ops_auth.sh
	@./scripts/verify_ops_auth.sh

dev-preflight:
	@chmod +x scripts/dev_preflight.sh
	@./scripts/dev_preflight.sh

# Trade DEV Inner Loop (program trade-dev-inner-loop) — topology / Live / post-clone bounce
assert-redis-ib-topology:
	@chmod +x scripts/assert_redis_ib_topology.sh
	@if [ "$(DRY_RUN)" = "1" ]; then ./scripts/assert_redis_ib_topology.sh --dry-run; else ./scripts/assert_redis_ib_topology.sh; fi

probe-dev-live-readiness:
	@chmod +x scripts/probe_dev_live_readiness.sh
	@if [ "$(DRY_RUN)" = "1" ]; then ./scripts/probe_dev_live_readiness.sh --dry-run; else ./scripts/probe_dev_live_readiness.sh; fi

bounce-dev-apis-after-clone:
	@chmod +x scripts/bounce_dev_apis_after_clone.sh
	@if [ "$(EXECUTE)" = "1" ]; then ./scripts/bounce_dev_apis_after_clone.sh --execute; else ./scripts/bounce_dev_apis_after_clone.sh --dry-run; fi

verify-domain-apis:
	@chmod +x scripts/verify_domain_apis.sh
	@./scripts/verify_domain_apis.sh

verify-wave-a-sessions:
	@chmod +x scripts/verify_wave_a_sessions.sh
	@./scripts/verify_wave_a_sessions.sh

# Usage: make switch-cutover-domain DOMAIN=docs MODE=legacy|new  |  DOMAIN=all-new
switch-cutover-domain:
	@chmod +x scripts/switch_cutover_domain.sh
	@./scripts/switch_cutover_domain.sh $(DOMAIN) $(MODE)

# Usage: make signoff-start SESSION=1  (backend prep; frontend: ../bifrost-trade-frontend/signoff-dev.sh)
signoff-start:
	@chmod +x scripts/signoff_start.sh
	@./scripts/signoff_start.sh $(if $(SESSION),$(SESSION),1)

check-cutover-env:
	@chmod +x scripts/check_cutover_env.sh
	@./scripts/check_cutover_env.sh

# Every `python <script>.py` in the rendered dev/stg/prod overlays must exist in its image
# (Dockerfile WORKDIR + COPY → sibling repo). The db-init Jobs crash-looped for a month on a
# path the image never had (2026-08-24 → 09-26).
check-entrypoint-paths:
	python3 scripts/check_entrypoint_paths.py

# ── Database ──────────────────────────────────────────────────────────────────

db-init:
	cd ../bifrost-trade-core && BIFROST_CONFIG=../bifrost-trade-core/config/config.yaml.example python scripts/db/db_refresh_schema.py

sync-dev-db-password: sync-dev-config

db-init-dev: sync-dev-config
	$(COMPOSE_DEV) exec -T -e BIFROST_CONFIG=/app/config/config.dev.yaml api-monitor \
		python /workspace/bifrost-trade-core/scripts/db/db_refresh_schema.py

db-shell:
	$(COMPOSE_DEV) exec postgres psql -U $${POSTGRES_USER:-bifrost} -d $${POSTGRES_DB:-bifrost_dev}

# ── Debug shells ──────────────────────────────────────────────────────────────

shell-redis:
	$(COMPOSE_DEV) exec redis redis-cli

# ── Documentation (MkDocs) ────────────────────────────────────────────────────

docs:
	./scripts/start_docs.sh

docs-build:
	python -c "from scripts.run_mkdocs import _ensure_doc_symlinks; _ensure_doc_symlinks()"
	python -m mkdocs build

# ── K3s bootstrap (LAN server — requires interactive sudo on target) ─────────

K3S_HOST ?= vision@192.168.10.73
K3S_NODE_IP ?= 192.168.10.73
# install-server.sh sets kubeconfig mode 644 — vision can kubectl without sudo over SSH
# Pinned cluster version for a server rebuild (agents join at the control-plane version).
K3S_VERSION ?= v1.35.5+k3s1
K3S_REMOTE_KUBECTL = KUBECONFIG=/etc/rancher/k3s/k3s.yaml k3s kubectl

k3s-install-remote:
	@chmod +x scripts/k3s/install-server.sh scripts/k3s/fetch-kubeconfig.sh
	scp scripts/k3s/install-server.sh $(K3S_HOST):~/install-k3s-server.sh
	@echo "Run on server (interactive sudo): ssh -t $(K3S_HOST) 'sudo K3S_VERSION=$(K3S_VERSION) bash ~/install-k3s-server.sh'"

k3s-install-remote-run:
	@chmod +x scripts/k3s/install-server.sh
	scp scripts/k3s/install-server.sh $(K3S_HOST):~/install-k3s-server.sh
	ssh -t $(K3S_HOST) 'sudo K3S_VERSION=$(K3S_VERSION) bash ~/install-k3s-server.sh'

k3s-verify-remote:
	ssh $(K3S_HOST) '$(K3S_REMOTE_KUBECTL) get nodes -o wide && $(K3S_REMOTE_KUBECTL) get ns | grep -E "cicd|bifrost|data"'

k3s-fetch-kubeconfig:
	@chmod +x scripts/k3s/fetch-kubeconfig.sh
	K3S_NODE_IP=$(K3S_NODE_IP) ./scripts/k3s/fetch-kubeconfig.sh $(K3S_HOST)

# Layer A — metrics-server (uses local kubeconfig; cluster API @ K3S_NODE_IP)
KUBECONFIG ?= $(HOME)/.kube/bifrost-k3s.yaml

k3s-install-metrics-remote:
	@chmod +x scripts/k3s/install-metrics-server.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-metrics-server.sh

k3s-install-observability-remote:
	@chmod +x scripts/k3s/install-kube-prometheus-stack.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-kube-prometheus-stack.sh

# NAS NFS — StorageClass nfs-hot / nfs-cold (UGREEN @ 192.168.10.20; run install-nfs-common-nodes.sh first)
k3s-install-nfs-common-nodes:
	@chmod +x scripts/k3s/install-nfs-common-nodes.sh
	./scripts/k3s/install-nfs-common-nodes.sh

k3s-install-nfs-provisioner:
	@chmod +x scripts/k3s/install-nfs-provisioner.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-nfs-provisioner.sh

k3s-verify-nfs-provisioner:
	@chmod +x scripts/k3s/verify-nfs-provisioner.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-nfs-provisioner.sh

# Data layer phase ① — CNPG operator + bifrost-postgres @ data namespace (D2-prime)
k3s-label-postgres-node:
	@chmod +x scripts/k3s/label-postgres-node.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/label-postgres-node.sh

k3s-install-cnpg-operator:
	@chmod +x scripts/k3s/install-cnpg-operator.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-cnpg-operator.sh

k3s-install-data-layer-phase0:
	@chmod +x scripts/k3s/install-data-layer-phase0.sh scripts/k3s/label-postgres-node.sh scripts/k3s/install-cnpg-operator.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-data-layer-phase0.sh

k3s-verify-data-layer-phase0:
	@chmod +x scripts/k3s/verify-data-layer-phase0.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-data-layer-phase0.sh

# Data layer phase ② — CNPG instances=2 + MinIO @ nfs-hot + barman WAL backup
k3s-label-postgres-standby-node:
	@chmod +x scripts/k3s/label-postgres-standby-node.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/label-postgres-standby-node.sh

k3s-install-data-layer-phase1:
	@chmod +x scripts/k3s/install-data-layer-phase1.sh scripts/k3s/label-postgres-node.sh scripts/k3s/label-postgres-standby-node.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-data-layer-phase1.sh

k3s-verify-data-layer-phase1:
	@chmod +x scripts/k3s/verify-data-layer-phase1.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-data-layer-phase1.sh

k3s-switchover-postgres-primary:
	@chmod +x scripts/k3s/switchover-postgres-primary.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/switchover-postgres-primary.sh

# Data layer phase ③ — STG cutover to CNPG @ data NS
k3s-migrate-stg-postgres-to-cnpg:
	@chmod +x scripts/k3s/migrate-stg-postgres-to-cnpg.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/migrate-stg-postgres-to-cnpg.sh

k3s-cutover-stg-data-layer-phase2:
	@chmod +x scripts/k3s/cutover-stg-data-layer-phase2.sh scripts/k3s/migrate-stg-postgres-to-cnpg.sh scripts/k3s/verify-data-layer-phase2-stg.sh scripts/k3s/verify-data-layer-phase1.sh scripts/sync_stg_config.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/cutover-stg-data-layer-phase2.sh

k3s-verify-data-layer-phase2-stg:
	@chmod +x scripts/k3s/verify-data-layer-phase2-stg.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-data-layer-phase2-stg.sh

# Data layer phase ④ — DEV cutover to CNPG @ data NS
k3s-migrate-dev-postgres-to-cnpg:
	@chmod +x scripts/k3s/migrate-dev-postgres-to-cnpg.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/migrate-dev-postgres-to-cnpg.sh

k3s-cutover-dev-data-layer-phase3:
	@chmod +x scripts/k3s/cutover-dev-data-layer-phase3.sh scripts/k3s/migrate-dev-postgres-to-cnpg.sh scripts/k3s/verify-data-layer-phase3-dev.sh scripts/k3s/verify-data-layer-phase2-stg.sh scripts/sync_dev_overlay_config.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/cutover-dev-data-layer-phase3.sh

k3s-verify-data-layer-phase3-dev:
	@chmod +x scripts/k3s/verify-data-layer-phase3-dev.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-data-layer-phase3-dev.sh

# Data layer phase ⑤ — PROD cutover (completed 2026-06-29: legacy .80 retired → CNPG bifrost_prod)
# One-shot migrate/backup scripts deleted — do not resurrect options_db / .80 as live PG.

k3s-clone-cnpg-prod-to-dev-stg:
	@chmod +x scripts/k3s/clone-cnpg-prod-to-dev-stg.sh scripts/k3s/fix-cnpg-db-ownership.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/clone-cnpg-prod-to-dev-stg.sh

k3s-fix-cnpg-db-ownership:
	@chmod +x scripts/k3s/fix-cnpg-db-ownership.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/fix-cnpg-db-ownership.sh $(DBS)

k3s-cutover-prod-data-layer-phase4:
	@chmod +x scripts/k3s/cutover-prod-data-layer-phase4.sh scripts/k3s/verify-data-layer-phase4-prod.sh scripts/k3s/verify-data-layer-phase3-dev.sh scripts/sync_prod_overlay_config.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/cutover-prod-data-layer-phase4.sh

k3s-verify-data-layer-phase4-prod:
	@chmod +x scripts/k3s/verify-data-layer-phase4-prod.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-data-layer-phase4-prod.sh

# Data layer phase ⑥ — Redis live/queue @ data NS
k3s-install-data-layer-phase5-redis:
	@chmod +x scripts/k3s/install-data-layer-phase5-redis.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-data-layer-phase5-redis.sh

k3s-verify-data-layer-phase5-data:
	@chmod +x scripts/k3s/verify-data-layer-phase5-data.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-data-layer-phase5-data.sh

k3s-cutover-stg-data-layer-phase5-redis:
	@chmod +x scripts/k3s/cutover-stg-data-layer-phase5-redis.sh scripts/k3s/verify-data-layer-phase5-stg.sh scripts/k3s/verify-data-layer-phase5-data.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/cutover-stg-data-layer-phase5-redis.sh

k3s-verify-data-layer-phase5-stg:
	@chmod +x scripts/k3s/verify-data-layer-phase5-stg.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-data-layer-phase5-stg.sh

k3s-cutover-dev-data-layer-phase5-redis:
	@chmod +x scripts/k3s/cutover-dev-data-layer-phase5-redis.sh scripts/k3s/verify-data-layer-phase5-dev.sh scripts/k3s/verify-data-layer-phase5-data.sh scripts/sync_dev_overlay_config.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/cutover-dev-data-layer-phase5-redis.sh

k3s-verify-data-layer-phase5-dev:
	@chmod +x scripts/k3s/verify-data-layer-phase5-dev.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-data-layer-phase5-dev.sh

k3s-cutover-prod-data-layer-phase5-redis:
	@chmod +x scripts/k3s/cutover-prod-data-layer-phase5-redis.sh scripts/k3s/verify-data-layer-phase5-prod.sh scripts/k3s/verify-data-layer-phase5-data.sh scripts/sync_prod_overlay_config.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/cutover-prod-data-layer-phase5-redis.sh

k3s-verify-data-layer-phase5-prod:
	@chmod +x scripts/k3s/verify-data-layer-phase5-prod.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-data-layer-phase5-prod.sh

# P1 — minimal Argo CD in cicd (Session S1; verify Ops Console → Delivery → GitOps probe)
k3s-install-argocd:
	@chmod +x scripts/k3s/install-argocd.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-argocd.sh

k3s-verify-argocd:
	@kubectl --kubeconfig $(KUBECONFIG) get deploy argocd-server -n cicd
	@kubectl --kubeconfig $(KUBECONFIG) get applications.argoproj.io -n cicd

# P3 — Gitea + Registry + Tekton + smoke Pipeline (Session S3; verify Ops Console → Delivery)
k3s-install-cicd-stack:
	@chmod +x scripts/k3s/install-cicd-stack.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-cicd-stack.sh

k3s-verify-cicd-stack:
	@kubectl --kubeconfig $(KUBECONFIG) get deploy registry gitea -n cicd
	@kubectl --kubeconfig $(KUBECONFIG) get deploy tekton-pipelines-controller -n tekton-pipelines
	@kubectl --kubeconfig $(KUBECONFIG) get pipeline bifrost-smoke -n cicd

# P4 — stg smoke images + k8s/overlays/stg + Argo Application bifrost-stg (Session S4)
k3s-install-bifrost-stg:
	@chmod +x scripts/k3s/install-bifrost-stg.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-bifrost-stg.sh

k3s-verify-bifrost-stg:
	@kubectl --kubeconfig $(KUBECONFIG) get application bifrost-stg -n cicd
	@kubectl --kubeconfig $(KUBECONFIG) get deploy,pods -n bifrost-stg
	@kubectl --kubeconfig $(KUBECONFIG) get pipeline bifrost-build-stg -n cicd

# S7 — Gitea primary Git + Tekton clone smoke (bifrost-trade-frontend)
# S7.5 — Gitea PVC + NodePort (repos survive pod restart)
k3s-install-gitea-persistent:
	@chmod +x scripts/k3s/install-gitea-persistent.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-gitea-persistent.sh

k3s-install-ci-frontend-git:
	@chmod +x scripts/k3s/install-ci-frontend-git.sh scripts/k3s/install-gitea-persistent.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-ci-frontend-git.sh

k3s-verify-ci-frontend-git:
	@kubectl --kubeconfig $(KUBECONFIG) get pvc gitea-data -n cicd
	@kubectl --kubeconfig $(KUBECONFIG) get task bifrost-git-clone-gitea -n cicd
	@kubectl --kubeconfig $(KUBECONFIG) get secret gitea-git-credentials -n cicd

# S8 — real frontend Kaniko build from Gitea (bifrost-trade-frontend + bifrost-ui)
k3s-install-ci-frontend-build:
	@chmod +x scripts/k3s/install-ci-frontend-build.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-ci-frontend-build.sh

k3s-verify-ci-frontend-build:
	@kubectl --kubeconfig $(KUBECONFIG) get pipeline bifrost-build-frontend-stg -n cicd
	@kubectl --kubeconfig $(KUBECONFIG) get task bifrost-kaniko-frontend-real -n cicd
	@kubectl --kubeconfig $(KUBECONFIG) get configmap bifrost-frontend-stg-dockerfile -n cicd
	@curl -sf http://192.168.10.73:30500/v2/bifrost-frontend/tags/list || echo "registry tag check skipped"

# S9 / Phase B — deliver-stg (9 APIs + frontend + nginx gateway)
# CI gate activation — Tekton Triggers + 3 CI pipelines + code-health ratchet Task.
# The pipeline YAML existed in git long before this; nothing had ever been applied.
k3s-install-ci-triggers:
	@chmod +x scripts/k3s/install-ci-triggers.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-ci-triggers.sh

k3s-verify-ci-triggers:
	@kubectl --kubeconfig $(KUBECONFIG) get deploy tekton-triggers-controller -n tekton-pipelines
	@kubectl --kubeconfig $(KUBECONFIG) get eventlistener bifrost-ci -n cicd
	@kubectl --kubeconfig $(KUBECONFIG) get svc el-bifrost-ci -n cicd
	@kubectl --kubeconfig $(KUBECONFIG) get task bifrost-code-health -n cicd
	@kubectl --kubeconfig $(KUBECONFIG) get pipeline bifrost-ci-frontend bifrost-ci-platform bifrost-ci-python -n cicd

# Point Gitea push webhooks at the CI EventListener. Without this the CI layer
# is installed but inert — pipelines exist and nothing ever fires.
k3s-install-ci-webhooks:
	@chmod +x scripts/k3s/install-ci-webhooks.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-ci-webhooks.sh

k3s-install-ci-deliver-stg:
	@chmod +x scripts/k3s/install-phase-b-stg.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-phase-b-stg.sh

k3s-verify-ci-deliver-stg:
	@kubectl --kubeconfig $(KUBECONFIG) get pipeline bifrost-deliver-stg -n cicd
	@kubectl --kubeconfig $(KUBECONFIG) get task bifrost-kaniko-all-apis-stg -n cicd
	@curl -sf -o /dev/null -w "stg-gateway HTTP %{http_code}\n" http://192.168.10.73:30880/
	@curl -sf -o /dev/null -w "stg-monitor HTTP %{http_code}\n" http://192.168.10.73:30880/api/monitor/status

# Phase B — stg v2 full stack (PG/Redis/nginx/9 APIs/frontend/worker/socket; Live TWS + Massive)
k3s-install-phase-b-stg:
	@chmod +x scripts/k3s/install-phase-b-stg.sh scripts/sync_stg_config.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-phase-b-stg.sh

k3s-verify-phase-b-stg:
	@kubectl --kubeconfig $(KUBECONFIG) get deploy -n bifrost-stg
	@kubectl --kubeconfig $(KUBECONFIG) get svc nginx -n bifrost-stg
	@curl -sf -o /dev/null -w "gateway %{http_code}\n" http://192.168.10.73:30880/
	@curl -sf -o /dev/null -w "monitor %{http_code}\n" http://192.168.10.73:30880/api/monitor/status

k3s-verify-phase-b-stg-v2:
	@chmod +x scripts/k3s/verify-phase-b-stg-v2.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-phase-b-stg-v2.sh

k3s-verify-w11-trade-k8s-native:
	@chmod +x scripts/k3s/verify-w11-trade-k8s-native.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-w11-trade-k8s-native.sh

k3s-verify-placement:
	@chmod +x scripts/k3s/verify-placement-governance.sh
	KUBECONFIG=$(KUBECONFIG) PLATFORM_API=$(PLATFORM_API) ./scripts/k3s/verify-placement-governance.sh

# Overlay config is the only K3s env config (TD-06): edit k8s/overlays/<env>/config/ directly.
check-overlay-configs:
	python3 scripts/check_overlay_configs.py

# TD-210: every Job / CronJob that connects to Postgres has a wait-pg initContainer (new-pod NetworkPolicy race).
check-pg-wait:
	python3 scripts/check_pg_wait.py

# TD-234: every pipeline that clones bifrost-ui takes uiRevision, and every ui-cloning CI gate runs on a ui push.
check-ui-revision:
	python3 scripts/check_ui_revision.py

# TD-448: platform Dockerfiles come from this run's infra clone, never ConfigMaps.
.PHONY: check-platform-deliver-dockerfiles
check-platform-deliver-dockerfiles:
	python3 -m unittest scripts/test_platform_deliver_dockerfiles.py -v

# TD-55: every Trade gateway prefix routes to its process and strips only itself (renders all 3 overlays).
check-trade-gateway-routes:
	python3 scripts/check_trade_gateway_routes.py

# TD-161: API monitors inside the API alert rules; TD-194: the latency rule reads the fine histogram
# and its threshold is below the largest finite bucket. LIVE=1 also asks Prometheus which API
# targets export no http_requests_total and which buckets each service's histogram really has.
check-http-metrics-coverage:
	python3 scripts/check_http_metrics_coverage.py $(if $(LIVE),--live,)

# TD-209: critical, backup / WAL / NAS MinIO alerts and Watchdog reach a receiver outside the
# cluster (the ntfy relay on Mac mini .50); LIVE=1 walks the running Alertmanager's routes.
check-alert-routing:
	python3 scripts/check_alert_routing.py $(if $(LIVE),--live,)

# W-38: promtool unit tests in k8s/monitoring/rule-tests/ against the PrometheusRules they name
# (BifrostNodeUnexpectedReboot). promtool from PATH, or the Prometheus image through docker.
check-alert-rules:
	python3 scripts/check_alert_rules.py
# W-68 B4 ①: host-exporters.sh against a throwaway origin (fake ssh / kubectl).
check-host-exporters: ; python3 -m unittest scripts/host-exporters/test_host_exporters.py
check-cluster-state-backup: ; python3 scripts/check_cluster_state_backup.py

# TD-204: the Ops platform ServiceAccounts can do what platform code needs and nothing more
# (STG observes, PROD maintains). Asks the API server; read-only.
check-platform-rbac:
	python3 -m unittest scripts/test_platform_rbac_secrets.py
	python3 -m pytest -q scripts/gitea/test_bootstrap_isolation.py
	python3 scripts/check_platform_rbac.py

# TD-253 / W-33: PROD platform-api and platform-workers share the patrol skill
# mount and PATROL_SKILLS_DIR / PATROL_MODE / PATROL_DISPATCH. The checklist
# prober and the patrol loop stay on platform-workers. Dispatch local, report-only.
check-platform-maintenance:
	python3 scripts/check_platform_maintenance.py

# TD-109: the ops-context.yaml mounted by platform STG and PROD is the platform
# repo's spine, byte for byte. PLATFORM_ROOT overrides the sibling checkout.
# CI runs the same check in ci-infra's statics stage against platform main.
check-ops-context-parity:
	PLATFORM_ROOT="$${PLATFORM_ROOT:-$(abspath ../bifrost-platform)}" python3 scripts/check_ops_context_parity.py --self-test
	PLATFORM_ROOT="$${PLATFORM_ROOT:-$(abspath ../bifrost-platform)}" python3 scripts/check_ops_context_parity.py

# TD-205: stg/prod data pods (Redis) have no LAN NodePort and no ipBlock ingress; LIVE=1 reads the cluster.
check-data-lan-exposure:
	python3 scripts/check_data_lan_exposure.py $(if $(LIVE),--live,)

# TD-238: a redis-server without a /data volume declares itself ephemeral (no AOF, --save ""),
# and every redis-server sets --maxmemory below its container memory limit.
check-redis-config:
	python3 scripts/check_redis_config.py

# TD-215: daemon port + /health livenessProbe, its PodMonitor and the BifrostTradeDaemon* rules
# (absent() twin, raw_broker rule gated on a TWS session). LIVE=1 also wants the PROD leader's
# heartbeat and raw_broker write timestamps in Prometheus.
check-daemon-liveness:
	python3 scripts/check_daemon_liveness.py $(if $(LIVE),--live,)

sync-stg-config:
	@chmod +x scripts/sync_stg_config.sh
	./scripts/sync_stg_config.sh

# Rebuild stg images (9 APIs + frontend + worker + socket) and rollout bifrost-stg
k3s-deliver-stg:
	@chmod +x scripts/k3s/run-deliver-stg.sh scripts/sync_stg_config.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/run-deliver-stg.sh

k3s-deliver-prod:
	@chmod +x scripts/k3s/run-deliver-prod.sh scripts/sync_prod_k8s_config.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/run-deliver-prod.sh

sync-platform-k8s-config:
	@chmod +x scripts/sync_platform_k8s_config.sh
	./scripts/sync_platform_k8s_config.sh

k3s-deliver-platform:
	@chmod +x scripts/k3s/run-deliver-platform.sh scripts/sync_platform_k8s_config.sh scripts/k3s/apply-cicd-platform-pipeline.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/run-deliver-platform.sh

# Tekton bifrost-deliver-platform + platform-stg overlay (grafana env). No PipelineRun.
k3s-apply-cicd-platform-pipeline:
	@chmod +x scripts/k3s/apply-cicd-platform-pipeline.sh scripts/sync_platform_k8s_config.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/apply-cicd-platform-pipeline.sh

k3s-install-platform-stg:
	@chmod +x scripts/sync_platform_k8s_config.sh
	./scripts/sync_platform_k8s_config.sh
	kubectl --kubeconfig $(KUBECONFIG) create namespace bifrost-platform-stg --dry-run=client -o yaml | kubectl --kubeconfig $(KUBECONFIG) apply -f -
	kubectl --kubeconfig $(KUBECONFIG) apply -k k8s/overlays/platform-stg
	kubectl --kubeconfig $(KUBECONFIG) apply -f k8s/cicd/applications/bifrost-platform-stg.yaml
	kubectl --kubeconfig $(KUBECONFIG) apply -f k8s/cicd/tekton/rbac-deliver-platform.yaml

k3s-apply-monitoring-scrape:
	@chmod +x scripts/k3s/apply-monitoring-scrape.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/apply-monitoring-scrape.sh

# Cluster platform-api viewer/operator/admin + Alertmanager webhook bearer, from .env
k3s-apply-platform-role-tokens:
	@chmod +x scripts/k3s/apply-platform-role-tokens.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/apply-platform-role-tokens.sh

k3s-verify-phase4-observability:
	@chmod +x scripts/k3s/verify-phase4-observability.sh
	KUBECONFIG=$(KUBECONFIG) PLATFORM_API=$(PLATFORM_API) ./scripts/k3s/verify-phase4-observability.sh

# Loki: render, commit, then plan_manifest k8s/monitoring/loki (TD-618).
k3s-render-loki:
	./scripts/k3s/render-loki.sh

# Promtail only; Loki is rendered (k3s-render-loki).
k3s-install-loki:
	@chmod +x scripts/k3s/install-loki.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-loki.sh

k3s-verify-phase5-observability:
	@chmod +x scripts/k3s/verify-phase5-observability.sh
	KUBECONFIG=$(KUBECONFIG) PLATFORM_API=$(PLATFORM_API) ./scripts/k3s/verify-phase5-observability.sh

# Trade NodePort entryPoints (:30880–30882) + cross-namespace IngressRoute backends
k3s-apply-traefik-helmchartconfig:
	kubectl --kubeconfig $(KUBECONFIG) apply -f k8s/system/traefik-helmchartconfig.yaml

k3s-cleanup-legacy-ib-deployments:
	@chmod +x scripts/k3s/cleanup-legacy-ib-deployments.sh
	NS=$(NS) KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/cleanup-legacy-ib-deployments.sh

k3s-verify-data-layer-backup:
	@chmod +x scripts/k3s/verify-data-layer-backup.sh scripts/k3s/ensure-minio-backup-bucket.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-data-layer-backup.sh

k3s-verify-phase-b-prod:
	@chmod +x scripts/k3s/verify-phase-b-prod.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-phase-b-prod.sh

k3s-verify-p3-prod-cutover:
	@chmod +x scripts/k3s/verify-p3-prod-cutover.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-p3-prod-cutover.sh

k3s-verify-p5b-prod-daemon-observe:
	@chmod +x scripts/k3s/verify-p5b-prod-daemon-observe.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/verify-p5b-prod-daemon-observe.sh

k3s-install-ci-deliver-prod:
	@chmod +x scripts/k3s/run-deliver-prod.sh
	kubectl --kubeconfig $(KUBECONFIG) apply -f k8s/cicd/tekton/task-verify-prod-deliver.yaml
	kubectl --kubeconfig $(KUBECONFIG) apply -f k8s/cicd/tekton/rbac-deliver-prod.yaml
	kubectl --kubeconfig $(KUBECONFIG) apply -f k8s/cicd/tekton/pipeline-deliver-prod.yaml
	kubectl --kubeconfig $(KUBECONFIG) apply -f k8s/cicd/applications/bifrost-prod.yaml

k3s-configure-registry:
	@chmod +x scripts/k3s/configure-insecure-registry.sh
	@echo "On each K3s node: sudo bash scripts/k3s/configure-insecure-registry.sh"
	@echo "Or remote: K3S_SSH_HOSTS=\"user@host ...\" ./scripts/k3s/configure-insecure-registry.sh"

# One-time agent join — set K3S_JOIN_HOST=user@gpu-server and K3S_TOKEN on target
K3S_JOIN_HOST ?=
K3S_URL ?= https://$(K3S_NODE_IP):6443

k3s-join-agent-remote:
	@test -n "$(K3S_JOIN_HOST)" || (echo "Set K3S_JOIN_HOST=user@host" >&2; exit 1)
	@chmod +x scripts/k3s/install-agent.sh
	scp scripts/k3s/install-agent.sh $(K3S_JOIN_HOST):~/install-k3s-agent.sh
	@echo "On target (interactive sudo):"
	@echo "  ssh -t $(K3S_JOIN_HOST) 'sudo K3S_URL=$(K3S_URL) K3S_TOKEN=<token> K3S_NODE_IP=<lan-ip> INSTALL_K3S_VERSION=$$(./scripts/k3s/control-plane-version.sh) bash ~/install-k3s-agent.sh'"

# P5a — 4090 gpu-server @ 192.168.10.60 (warehouse + compute + GPU)
K3S_GPU_HOST ?= vision@192.168.10.60
K3S_GPU_NODE_IP ?= 192.168.10.60
K3S_BOOTSTRAP_HOST ?= vision@192.168.10.73

k3s-join-gpu-server:
	@chmod +x scripts/k3s/join-gpu-server.sh scripts/k3s/label-gpu-server.sh scripts/k3s/fetch-join-token.sh scripts/k3s/install-agent.sh scripts/k3s/configure-insecure-registry.sh
	GPU_HOST=$(K3S_GPU_HOST) K3S_NODE_IP=$(K3S_GPU_NODE_IP) BOOTSTRAP_HOST=$(K3S_BOOTSTRAP_HOST) KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/join-gpu-server.sh

# ubt-k3s-04 @ 192.168.10.75 — general K3s agent
K3S_UBT04_HOST ?= vision@192.168.10.75
K3S_UBT04_NODE_IP ?= 192.168.10.75

k3s-join-ubt-k3s-04:
	@chmod +x scripts/k3s/join-ubt-k3s-04.sh scripts/k3s/fetch-join-token.sh scripts/k3s/install-agent.sh scripts/k3s/configure-insecure-registry.sh
	AGENT_HOST=$(K3S_UBT04_HOST) K3S_NODE_IP=$(K3S_UBT04_NODE_IP) BOOTSTRAP_HOST=$(K3S_BOOTSTRAP_HOST) KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/join-ubt-k3s-04.sh

# ubt-k3s-05 @ 192.168.10.77 — general K3s agent
K3S_UBT05_HOST ?= vision@192.168.10.77
K3S_UBT05_NODE_IP ?= 192.168.10.77

k3s-join-ubt-k3s-05:
	@chmod +x scripts/k3s/join-ubt-k3s-05.sh scripts/k3s/fetch-join-token.sh scripts/k3s/install-agent.sh scripts/k3s/configure-insecure-registry.sh
	AGENT_HOST=$(K3S_UBT05_HOST) K3S_NODE_IP=$(K3S_UBT05_NODE_IP) BOOTSTRAP_HOST=$(K3S_BOOTSTRAP_HOST) KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/join-ubt-k3s-05.sh

# ubt-k3s-06 @ 192.168.10.79 left the cluster on 2026-10-17 to be the agent host
# (scripts/agent-host/); it has no join target any more.

k3s-fetch-join-token:
	@chmod +x scripts/k3s/fetch-join-token.sh
	BOOTSTRAP_HOST=$(K3S_BOOTSTRAP_HOST) ./scripts/k3s/fetch-join-token.sh

k3s-label-gpu-server:
	@chmod +x scripts/k3s/label-gpu-server.sh
	KUBECONFIG=$(KUBECONFIG) GPU_NODE_NAME=gpu-server ./scripts/k3s/label-gpu-server.sh

# Step 2 — compute workloads on gpu-server (Ollama, scale-to-zero).
# gpu-warehouse-up/down refuse: data-warehouse MinIO was removed (TD-237).
gpu-install-compute-stack:
	@chmod +x scripts/k3s/install-compute-stack.sh scripts/k3s/gpu-workload.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/install-compute-stack.sh

gpu-workloads-status:
	@chmod +x scripts/k3s/gpu-workload.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/gpu-workload.sh status

gpu-ollama-up:
	@chmod +x scripts/k3s/gpu-workload.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/gpu-workload.sh ollama-up

gpu-ollama-down:
	@chmod +x scripts/k3s/gpu-workload.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/gpu-workload.sh ollama-down

gpu-warehouse-up:
	@chmod +x scripts/k3s/gpu-workload.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/gpu-workload.sh warehouse-up

gpu-warehouse-down:
	@chmod +x scripts/k3s/gpu-workload.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/gpu-workload.sh warehouse-down

gpu-workloads-up:
	@chmod +x scripts/k3s/gpu-workload.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/gpu-workload.sh all-up

gpu-workloads-down:
	@chmod +x scripts/k3s/gpu-workload.sh
	KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/gpu-workload.sh all-down

# Step 3 — WOL wake + idle poweroff (runs on bootstrap by default)
gpu-power-manager:
	@chmod +x scripts/k3s/gpu-node-power-manager.sh
	GPU_POWER_ENV=$(CURDIR)/config/gpu-node-power.env KUBECONFIG=$(KUBECONFIG) ./scripts/k3s/gpu-node-power-manager.sh

gpu-install-power-manager:
	@chmod +x scripts/k3s/install-gpu-power-manager.sh scripts/k3s/install-gpu-power-manager-remote.sh
	@test -f config/gpu-node-power.env || cp config/gpu-node-power.env.example config/gpu-node-power.env
	GPU_POWER_ENV=$(CURDIR)/config/gpu-node-power.env ./scripts/k3s/install-gpu-power-manager.sh

# ── Cleanup ───────────────────────────────────────────────────────────────────

# WARNING: prune removes Docker builder cache — avoid during active 2C signoff rebuild loops.
clean:
	$(COMPOSE_DEV) down --remove-orphans
	docker system prune -f

# Wave 4: Flex tokens → plugin-flex-query/bifrost-flex-tokens
sync-flex-tokens:
	bash scripts/sync_flex_tokens.sh

# ── Agent 治理配置 ────────────────────────────────────────────────────────────

# 治理配置一致性校验。治理层位于 agent-config/，
# 并在工作区根 (../) symlink 回 CLAUDE.md / .claude / .mcp.json / scripts。
# 见工作区 CLAUDE.md §7
check-agent-parity:
	bash agent-config/scripts/check-governance-consistency.sh

# 代码健康度棘轮 — 结构性腐化的机械闸门（重复函数、超大文件、契约覆盖、镜像版本档数）。
# 与 check-legacy-css.sh 同一契约：指标只许下降；低于基线时必须调低 baselines.env，
# 否则让出来的地会被悄悄吃回去。缺失的 repo 报 NOT MEASURED，绝不当作 0。
check-code-health:
	bash agent-config/scripts/code-health/scan.sh

# TD-85 role matrix: ACL parser and the expected-vs-actual compare. No database.
test-role-matrix:
	python3 -m unittest discover -s k8s/data/role-matrix -p 'test_*.py'
check-maintainers: ; python3 scripts/check_maintainers.py
check-config-secrets: ; python3 scripts/scrub_config_secrets.py --check && python3 -m unittest scripts/test_scrub_config_secrets.py
check-hardcoded-paths: ; git -C agent-config fetch -q origin && python3 agent-config/scripts/check_hardcoded_paths.py --ref origin/main && python3 -m unittest agent-config/scripts/test_check_hardcoded_paths.py
check-monitoring-persistence: ; python3 scripts/check_monitoring_persistence.py && python3 -m unittest scripts/test_check_monitoring_persistence.py
check-pitr-drill: ; python3 scripts/check_pitr_drill_manifest.py

# Work 564: local-only S0 / PV0 contracts. No kubectl queries or HTTP listeners.
S0_PYTHON ?= python3
.PHONY: check-landing-s0 check-plan-view
check-landing-s0:
	$(S0_PYTHON) -m pytest -q scripts/cicd/test_landing_s0.py scripts/cicd/test_landing_owner_steps.py scripts/cicd/test_tekton_reader.py scripts/cicd/test_task_gitea_mirror_sync.py scripts/gitea/test_landing_drill_token.py scripts/gitea/test_protect_repo_offline.py scripts/gitea/test_s7_owner_apply.py scripts/agent-host/test_landing_probe_offline.py scripts/test_platform_rbac_secrets.py
	$(S0_PYTHON) scripts/check_admission_guards.py

check-plan-view:
	$(S0_PYTHON) agent-config/scripts/validate_plan_view.py
	$(S0_PYTHON) -m unittest discover -s agent-config/scripts -p test_validate_plan_view.py
