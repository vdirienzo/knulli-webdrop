"""Brazilian Portuguese (pt-BR) message catalog for KNULLI WebDrop."""

CATALOG = {
    # -- QR screen ---------------------------------------------------------
    "qr.footer.scan": "Escaneie o código com seu celular",
    "qr.footer.scan_or_pin": "Escaneie o código ou digite o PIN",
    "qr.footer.back": "Pressione qualquer botão para voltar",
    "qr.pin.label": "PIN {pin}",
    "qr.fallback.open": "Abra este endereço no seu celular:",
    "qr.fallback.open_ascii": "Abra este endereco no seu celular:",
    "qr.error.qr_failed": "Não foi possível gerar o código QR.",
    "qr.error.port_invalid": "A porta deve estar entre 1 e 65535.",
    "qr.error.png_write_failed": "Não foi possível gravar o PNG: {error}",
    "qr.error.missing_pin": "O PIN do KNULLI WebDrop não foi encontrado.",
    "qr.state.no_network": "Sem conexão Wi-Fi",
    "qr.state.no_network_body": (
        "Conecte o console a uma rede Wi-Fi para mostrar o endereço."
    ),
    "qr.state.port_busy": "A porta já está em uso.",
    "qr.state.port_busy_body": (
        "A porta {port} não está disponível. Feche o outro aplicativo ou "
        "altere a porta em config.json."
    ),
    "qr.state.bind_error": "Não foi possível iniciar o servidor.",
    "qr.state.bind_error_body": (
        "Não foi possível abrir a porta {port} (erro {errno})."
    ),
    "qr.state.config_error": "A configuração não é válida.",
    "qr.state.config_error_body": (
        "Verifique o arquivo config.json e abra o aplicativo novamente."
    ),
    "qr.state.table_error": "A lista de sistemas não foi encontrada.",
    "qr.state.table_error_body": (
        "Verifique o es_systems.cfg no console."
    ),
    "qr.state.server_error": "O servidor parou inesperadamente.",
    "qr.state.server_error_body": (
        "Feche o aplicativo e abra-o novamente."
    ),
    "qr.state.screen_error_body": (
        "Verifique se o SDL está disponível e tente novamente."
    ),
    "qr.state.already_open": "O KNULLI WebDrop já está aberto.",
    "qr.state.already_open_body": (
        "Feche a outra janela do KNULLI WebDrop antes de abri-lo novamente."
    ),
    "qr.state.press_back": "Pressione qualquer botão para voltar",

    # -- Classifier --------------------------------------------------------
    "classify.no_extension": "O arquivo não tem extensão.",
    "classify.unknown_extension": (
        "A extensão .{ext} não está listada em es_systems.cfg."
    ),
    "classify.single_owner": "Somente {system} aceita .{ext}.",
    "classify.md_not_rom": "Um arquivo .md não é uma ROM de Mega Drive.",
    "classify.md_not_megadrive": "Um arquivo .md não é uma ROM de Mega Drive.",
    "classify.default_shared": (
        ".{ext} é aceito por vários sistemas; {system} por padrão."
    ),
    "classify.ambiguous_shared": {
        "one": ".{ext} é aceito por {count} sistema.",
        "other": ".{ext} é aceito por {count} sistemas.",
    },
    "classify.signature_header": "O cabeçalho do arquivo indica {system}.",
    "classify.no_inner_roms": (
        "O arquivo compactado não contém nenhuma ROM reconhecível."
    ),
    "classify.inner_mismatch": (
        "O conteúdo ({joined}) não corresponde a nenhum sistema."
    ),
    "classify.inner_single": (
        "Dentro dele há {joined}; somente {system} aceita esse conteúdo."
    ),
    "classify.inner_header": (
        "Dentro dele há um .{ext} com cabeçalho de {system}."
    ),
    "classify.inner_default": "Dentro dele há .{ext} e {system} por padrão.",
    "classify.inner_ambiguous": {
        "one": "Dentro dele há {joined} e {count} sistema o aceita.",
        "other": "Dentro dele há {joined} e {count} sistemas o aceitam.",
    },
    "classify.manual_system": "Você escolheu {system}.",
    "classify.warning.container_extract": (
        "{system} não aceita .{ext}: extraia o arquivo e envie o conteúdo."
    ),
    "classify.warning.container_maybe": (
        "{system} não aceita .{ext}: pode não aparecer."
    ),

    # -- Archives ----------------------------------------------------------
    "archive.zip.corrupt": "O .zip está corrompido.",
    "archive.zip.encrypted": "O .zip está criptografado.",
    "archive.zip.empty": "O .zip está vazio.",
    "archive.zip.too_many": "O .zip contém arquivos demais.",
    "archive.zip.too_large": "O .zip tem nomes de arquivo longos demais.",
    "archive.7z.corrupt_or_encrypted": "O .7z está corrompido ou criptografado.",
    "archive.7z.encrypted": "O .7z está criptografado.",
    "archive.7z.empty": "O .7z está vazio.",
    "archive.7z.too_many": "O .7z contém arquivos demais.",
    "archive.7z.too_large": "O .7z tem nomes de arquivo longos demais.",
    "archive.7z.unavailable": (
        "Não é possível inspecionar arquivos .7z neste console."
    ),
    "archive.not_archive": "Não é um arquivo compactado.",

    # -- Storage -----------------------------------------------------------
    "storage.empty_name": "O nome está vazio.",
    "storage.invalid_utf8": "O nome não é UTF-8 válido.",
    "storage.name_too_long": "O nome é longo demais.",
    "storage.invalid_chars": "O nome contém caracteres inválidos.",
    "storage.dir_unreadable": "Não foi possível ler a pasta.",
    "storage.exists_file": "Já existe um arquivo com esse nome.",
    "storage.exists_dir": "Já existe uma pasta com esse nome.",
    "storage.cross_device": (
        "Não foi possível salvar o arquivo: a pasta temporária está em outro disco."
    ),
    "storage.save_failed": "Não foi possível salvar o arquivo.",
    "storage.not_in_source": "O arquivo não está mais nesse sistema.",
    "storage.exists_dest": (
        "Já existe um arquivo com esse nome no sistema de destino."
    ),
    "storage.move_failed": "Não foi possível mover o arquivo.",

    # -- Server ------------------------------------------------------------
    "server.too_many_connections": "Muitas conexões. Tente novamente.",
    "server.internal_error": "Erro interno do servidor.",
    "server.not_found": "Não encontrado.",
    "server.invalid_request": "Solicitação inválida.",
    "server.request_interrupted": "A solicitação foi interrompida.",
    "server.unauthorized": "Não autorizado.",
    "server.invalid_pin": "PIN incorreto ou expirado.",
    "server.auth_disabled": "O acesso com PIN está desativado.",
    "server.rate_limited": {
        "one": "Muitas tentativas. Aguarde {count} segundo.",
        "other": "Muitas tentativas. Aguarde {count} segundos.",
    },
    "server.pin_locked": (
        "Muitas tentativas. Feche e abra novamente o KNULLI WebDrop no "
        "console para obter um novo PIN."
    ),
    "server.session_expired": "Sua sessão expirou.",
    "server.cross_origin": "Origem não permitida.",
    "server.unsupported_media_type": "Tipo de conteúdo não suportado.",
    "server.invalid_config": "Configuração inválida.",
    "server.settings_invalid": "Configuração inválida.",
    "server.port_read_only": (
        "A porta é alterada no arquivo de configuração do console."
    ),
    "server.config_write_failed": "Não foi possível salvar a configuração.",
    "server.unknown_system": "Sistema desconhecido.",
    "server.invalid_overwrite": "O parâmetro overwrite não é válido.",
    "server.bad_overwrite": "O parâmetro overwrite não é válido.",
    "server.transfer_encoding": "Transfer-Encoding não é suportado.",
    "server.missing_length": "O envio não informa seu tamanho.",
    "server.invalid_length": "Comprimento inválido.",
    "server.bad_length": "Comprimento inválido.",
    "server.too_large": "O arquivo é muito grande.",
    "server.file_too_large": "O arquivo é muito grande.",
    "server.no_space": "Não há espaço suficiente.",
    "server.upload_interrupted": "O envio foi interrompido.",
    "server.upload_closing": (
        "O servidor está sendo encerrado e não aceita mais envios."
    ),
    "server.file_already_there": "O arquivo já está nesse sistema.",
    "server.already_in_system": "O arquivo já está nesse sistema.",
    "server.es_unreachable": "O EmulationStation não respondeu.",
    "server.manual_system": "Você escolheu {system}.",
    "server.system_rejects_extension": (
        "{system} não aceita .{ext}: pode não aparecer."
    ),
    "server.unknown_error": "Erro interno do servidor.",
    "server.overloaded": "Muitas conexões. Tente novamente.",
    "server.already_open": "O KNULLI WebDrop já está aberto.",

    # -- Web UI: brand, header and common ---------------------------------
    "ui.brand": "KNULLI WebDrop",
    "ui.noscript": "O KNULLI WebDrop precisa de JavaScript.",
    "ui.header.settings": "Configurações",
    "ui.header.refresh": "Atualizar lista",
    "ui.header.logout": "Sair",
    "ui.free_space": "{size} livres",
    "ui.header.free_space": "{size} livres",
    "ui.common.close": "Fechar",
    "ui.common.cancel": "Cancelar",
    "ui.common.confirm": "Confirmar",
    "ui.common.retry": "Tentar novamente",
    "ui.common.done": "Concluído",
    "ui.language.label": "Idioma",
    "ui.language.es": "Español",
    "ui.language.en": "English",
    "ui.language.fr": "Français",
    "ui.language.it": "Italiano",
    "ui.language.de": "Deutsch",
    "ui.language.pt-BR": "Português (Brasil)",
    "ui.theme.label": "Tema",
    "ui.theme.button": "Tema: {name}",

    # -- Web UI: bay / drop zone ------------------------------------------
    "ui.drop.aria": "Zona para arrastar arquivos",
    "ui.drop.title": "Arraste suas ROMs aqui ou toque para escolher",
    "ui.drop.subtitle": (
        "Cada arquivo é colocado automaticamente no sistema certo. Você "
        "sempre pode alterar."
    ),
    "ui.drop.choose": "Escolher arquivos",
    "ui.drop.dragging": "Solte para adicionar",
    "ui.bay.title.desktop": "Arraste suas ROMs aqui ou escolha arquivos",
    "ui.bay.title.touch": "Toque para escolher suas ROMs",
    "ui.bay.hint": (
        "Cada arquivo vai para o sistema certo. Você pode alterar antes ou "
        "depois de enviar."
    ),
    "ui.bay.choose": "Escolher arquivos",
    "ui.bay.dragging": "Solte para adicionar",
    "ui.bay.systems": {
        "one": "{count} sistema",
        "other": "{count} sistemas",
    },

    # -- Web UI: tray and dock --------------------------------------------
    "ui.tray.title": "Bandeja",
    "ui.tray.aria": "Arquivos na bandeja",
    "ui.tray.clear": "Limpar",
    "ui.tray.clear_busy": "Aguarde o envio ou a movimentação terminar",
    "ui.tray.empty.title": "Nenhum arquivo ainda.",
    "ui.tray.empty.hint": "Escolha suas ROMs acima para prepará-las.",
    "ui.tray.count": {
        "one": "{count} arquivo",
        "other": "{count} arquivos",
    },
    "ui.tray.cleared": "Bandeja limpa.",
    "ui.tray.removed": "{file} removido da lista.",
    "ui.dock.upload_one": "Enviar 1 arquivo",
    "ui.dock.upload_many": "Enviar {count} arquivos",
    "ui.dock.uploading": "Enviando...",
    "ui.dock.moving": "Movendo...",
    "ui.dock.comparing": "Verificando arquivos...",
    "ui.dock.ready": {
        "one": "{count} pronto",
        "other": "{count} prontos",
    },
    "ui.dock.attention": {
        "one": "{count} precisa de sistema",
        "other": "{count} precisam de sistema",
    },
    "ui.dock.saved": {
        "one": "{count} salvo",
        "other": "{count} salvos",
    },
    "ui.dock.conflicts": {
        "one": "{count} conflito",
        "other": "{count} conflitos",
    },
    "ui.dock.errors": {
        "one": "{count} erro",
        "other": "{count} erros",
    },
    "ui.dock.review": {
        "one": "{count} para revisar",
        "other": "{count} para revisar",
    },
    "ui.dock.progress": "Enviando {done} de {total} · {percent}",
    "ui.dock.moving_progress": "Movendo arquivo... {percent}",
    "ui.dock.offline": "Sem conexão com o console",
    "ui.dock.busy_reason": "Aguarde o envio ou a movimentação terminar",
    "ui.dock.disabled.needs_system": (
        "Escolha um sistema para os arquivos pendentes"
    ),
    "ui.dock.disabled.conflict": "Resolva o conflito para continuar",
    "ui.dock.disabled.errors": "Verifique os erros para continuar",
    "ui.dock.disabled.none_ready": "Nenhum arquivo pronto",
    "ui.dock.progress.aria": "Progresso do envio",
    "ui.progress.aria": "Progresso do envio",
    "ui.progress.text": "{state}... {percent}",

    # -- Web UI: actions ---------------------------------------------------
    "ui.actions.upload": "Enviar",
    "ui.actions.clear": "Limpar",
    "ui.action.replace": "Substituir",
    "ui.action.skip": "Ignorar",
    "ui.action.retry": "Tentar novamente",
    "ui.actions.replace": "Substituir",
    "ui.actions.skip": "Ignorar",
    "ui.actions.retry": "Tentar novamente",
    "ui.actions.retry_move": "Tentar mover novamente",
    "ui.actions.remove": "Remover",
    "ui.actions.remove_file": "Remover {file}",
    "ui.actions.remove_saved": "Remover {file} da lista",
    "ui.actions.move_companion": "Mover também",

    # -- Web UI: order table labels (legacy table/mobile labels) -----------
    "ui.table.file": "Arquivo",
    "ui.table.size": "Tamanho",
    "ui.table.system": "Sistema",
    "ui.table.status": "Status",

    # -- Web UI: row states and substates ---------------------------------
    "state.clasificando": "Classificando...",
    "state.listo": "Pronto para enviar",
    "state.elige-sistema": "Escolha um sistema",
    "state.elige_sistema": "Escolha um sistema",
    "state.falta-sistema": "Falta escolher o sistema",
    "state.subiendo": "Enviando",
    "state.guardado": "Salvo",
    "state.revisar": "Salvo; verifique o sistema",
    "state.conflicto": "Conflito",
    "state.error": "Erro",
    "state.omitido": "Ignorado",
    "state.moviendo": "Movendo...",
    "state.error-mover": "Não foi possível mover",
    "state.error_mover": "Não foi possível mover",
    "ui.state.clasificando": "Classificando...",
    "ui.state.listo": "Pronto para enviar",
    "ui.state.elige-sistema": "Escolha um sistema",
    "ui.state.subiendo": "Enviando",
    "ui.state.guardado": "Salvo",
    "ui.state.revisar": "Salvo; verifique o sistema",
    "ui.state.conflicto": "Conflito",
    "ui.state.error": "Erro",
    "ui.state.omitido": "Ignorado",
    "ui.state.moviendo": "Movendo...",
    "ui.state.error-mover": "Não foi possível mover",
    "ui.badge.detected": "Detectado",
    "ui.badge.suggested": "Sugerido",
    "ui.badge.automatic": "Automático",
    "ui.badge.review": "Revisar",
    "ui.badge.conflict": "Conflito",
    "ui.badge.error": "Erro",
    "ui.row.classifying": "Verificando arquivo...",
    "ui.row.reading_zip": "Lendo o ZIP...",
    "ui.row.searching_system": "Procurando sistema...",
    "ui.row.ready": "Pronto para enviar",
    "ui.row.auto.preview_reason": (
        "Parece {system}; será confirmado ao enviar."
    ),
    "ui.row.auto.deferred_reason": (
        "O sistema é decidido ao analisar o arquivo."
    ),
    "ui.row.auto.sevenzip_reason": (
        "Os arquivos .7z são analisados no console ao enviar."
    ),
    "ui.row.missing_system": "Falta escolher o sistema",
    "ui.row.missing_system.upload422": (
        "Não foi possível identificar o sistema. Escolha um e envie novamente."
    ),
    "ui.row.candidates": {
        "one": "{count} sistema aceita este arquivo",
        "other": "{count} sistemas aceitam este arquivo",
    },
    "ui.row.uploading": "Enviando... {percent}",
    "ui.row.saved": "Salvo em {system}",
    "ui.row.review": "Salvo em {system}; verifique o sistema",
    "ui.row.conflict": (
        "Já existe um arquivo com esse nome em {system}"
    ),
    "ui.row.conflict_hint": "Substituir sobrescreve o arquivo.",
    "ui.row.omitted": "Ignorado",
    "ui.row.failed_check": "Não foi possível verificar",
    "ui.row.failed_upload": "Não foi possível enviar",
    "ui.row.moving_to": "Movendo para {system}...",
    "ui.row.move_failed": (
        "Não foi possível mover para {dest}. Continua em {origin}."
    ),
    "ui.row.linked": "Vinculado com {files}",
    "ui.row.companion_away": "Seu companheiro está em {system}.",
    "ui.row.session_expired": (
        "Sessão expirada. Entre novamente e tente outra vez."
    ),
    "ui.row.upload_interrupted": (
        "Envio interrompido. Verifique a conexão e tente novamente."
    ),
    "ui.row.check_interrupted": (
        "Não foi possível verificar. Verifique a conexão e tente novamente."
    ),
    "ui.row.no_space": "Não há espaço suficiente. Restam {free}.",
    "ui.row.too_large": "O arquivo excede o tamanho máximo permitido.",
    "ui.row.archive_error": (
        "Não foi possível ler o arquivo compactado."
    ),
    "ui.row.archive_error_hint": (
        "Você pode escolher um sistema manualmente ou remover o arquivo."
    ),
    "ui.row.preview_confirm": "Será confirmado ao enviar",
    "ui.row.preview_pending_header": (
        "Será decidido ao enviar (pelo cabeçalho)"
    ),
    "ui.row.preview_fallback": (
        "Não foi possível ler o índice do ZIP; será decidido ao enviar."
    ),
    "ui.row.preview_changed": (
        "Salvo em {system}; a prévia dizia {preview}."
    ),
    "ui.row.move_conflict": (
        "Já existe um arquivo em {system}. Escolha outro sistema."
    ),
    "ui.system.label": "Sistema",
    "ui.system.choose": "Escolher sistema",
    "ui.system.choose_for": (
        "Alterar sistema de {file}. Sistema atual: {system}"
    ),
    "ui.system.change_saved_for": (
        "Alterar sistema de {file}. Salvo em {system}"
    ),
    "ui.system.auto": "Automático",
    "ui.system.auto_sub": "Decidido ao enviar",
    "ui.system.searching": "Procurando sistema...",
    "ui.system.reading_zip": "Lendo o ZIP...",
    "ui.note.remembered": "Sua escolha anterior",
    "ui.note.companion": "Seu companheiro está em {system}.",
    "ui.note.system_applied": {
        "one": "Sistema aplicado a {file} e {count} arquivo vinculado",
        "other": "Sistema aplicado a {file} e {count} arquivos vinculados",
    },

    # -- Web UI: system picker --------------------------------------------
    "ui.picker.title": "Escolha um sistema",
    "ui.picker.aria": "Escolha um sistema",
    "ui.picker.heading": "Escolher sistema",
    "ui.picker.context": "Para {file}",
    "ui.picker.auto_note": (
        "Automático: o console decide o sistema ao enviar"
    ),
    "ui.picker.search": "Buscar sistema...",
    "ui.picker.search_aria": "Buscar sistema",
    "ui.picker.search_placeholder": "Nome, sigla ou extensão",
    "ui.picker.search_hint": (
        "Filtre por nome, sigla ou extensão."
    ),
    "ui.picker.clear_search": "Limpar busca",
    "ui.picker.close": "Fechar",
    "ui.picker.automatic": "Automático",
    "ui.picker.automatic_meta": "Decidido ao enviar",
    "ui.picker.suggested": "Sugeridos",
    "ui.picker.recent": "Recentes",
    "ui.picker.all": "Todos os sistemas",
    "ui.picker.results": "Resultados",
    "ui.picker.current": "Atual",
    "ui.picker.selected": "Selecionado",
    "ui.picker.selected_live": "{system} selecionado",
    "ui.picker.empty": "Nenhum sistema encontrado.",
    "ui.picker.empty_title": "Nenhum sistema corresponde a “{q}”.",
    "ui.picker.empty_hint": (
        "Tente o nome, uma sigla ou uma extensão (por exemplo “snes” ou "
        "“.sfc”)."
    ),
    "ui.picker.empty_show_all": "Ver todos os sistemas",
    "ui.picker.no_results": "Sem resultados",
    "ui.picker.count": {
        "one": "{count} sistema",
        "other": "{count} sistemas",
    },
    "ui.picker.candidates_more": {
        "one": "{count} sistema aceita este arquivo; exibindo 5.",
        "other": "{count} sistemas aceitam este arquivo; exibindo 5.",
    },
    "ui.picker.linked_note": "Também será alterado: {files}",
    "ui.select.placeholder": "Escolha um sistema...",
    "ui.select.auto": "Decidido ao enviar",
    "ui.select.suggested": "Sugeridos",
    "ui.select.all": "Todos",

    # -- Web UI: PIN login -------------------------------------------------
    "ui.login.heading": "Acesso",
    "ui.login.title": "Conecte-se ao seu console",
    "ui.login.lead": "Digite o PIN exibido no console.",
    "ui.login.label": (
        "Digite o PIN de 6 dígitos exibido no console em "
        "Tools → KNULLI WebDrop."
    ),
    "ui.login.pin_label": "PIN de 6 dígitos",
    "ui.login.hint": (
        "Somente números; você pode colar o PIN com espaços."
    ),
    "ui.login.pin_hint": "Somente números, por exemplo 482913.",
    "ui.login.submit": "Entrar",
    "ui.login.checking": "Verificando...",
    "ui.login.submitting": "Verificando PIN...",
    "ui.login.success": "Sessão iniciada.",
    "ui.login.format_error": "Digite os 6 dígitos do PIN.",
    "ui.login.missing": "Digite os 6 dígitos do PIN.",
    "ui.login.invalid": (
        "PIN incorreto ou expirado. Abra Tools → KNULLI WebDrop no "
        "console para ver o PIN atual."
    ),
    "ui.login.wrong": (
        "PIN incorreto. Verifique os 6 dígitos exibidos no console."
    ),
    "ui.login.rate_limited": {
        "one": "Muitas tentativas. Aguarde {count} segundo.",
        "other": "Muitas tentativas. Aguarde {count} segundos.",
    },
    "ui.login.too_many": (
        "Muitas tentativas. Aguarde {seconds} s antes de tentar novamente."
    ),
    "ui.login.can_retry": "Você pode tentar novamente.",
    "ui.login.locked": (
        "Muitas tentativas. Feche e abra novamente o KNULLI WebDrop no "
        "console para obter um novo PIN."
    ),
    "ui.login.rate_wait": (
        "Muitas tentativas. Aguarde alguns minutos antes de tentar novamente."
    ),
    "ui.login.session_expired": (
        "Sua sessão expirou. Digite o PIN exibido no console."
    ),
    "ui.login.session_expired_long": (
        "Sua sessão expirou. Digite o PIN exibido no console para "
        "continuar."
    ),
    "ui.login.network": "Não foi possível conectar-se ao console.",
    "ui.login.network_long": (
        "Não foi possível alcançar o console. Verifique a rede Wi-Fi. Se o "
        "aplicativo estiver fechado, abra Tools → KNULLI WebDrop no console."
    ),
    "ui.login.server_stopped": (
        "O KNULLI WebDrop não está em execução. Abra Tools → KNULLI WebDrop "
        "no console para iniciá-lo."
    ),
    "ui.login.instructions": (
        "No console, abra Tools → KNULLI WebDrop: o PIN de 6 dígitos "
        "aparece abaixo do código QR."
    ),
    "ui.login.scan_alternative": (
        "Você também pode escanear o código QR com a câmera."
    ),
    "ui.login.logout": "Encerrar sessão neste dispositivo",
    "ui.login.logout_busy": (
        "Aguarde o envio terminar para encerrar a sessão."
    ),
    "ui.login.logged_out": "Sessão encerrada.",

    # -- Web UI: settings --------------------------------------------------
    "ui.settings.open": "Abrir configurações",
    "ui.settings.heading": "Configurações",
    "ui.settings.close": "Fechar",
    "ui.settings.done": "Concluído",
    "ui.settings.save": "Salvar",
    "ui.settings.saved": "Configurações salvas.",
    "ui.settings.save_error": "Não foi possível salvar as configurações.",
    "ui.settings.invalid": "Configuração inválida.",
    "ui.settings.language": "Idioma",
    "ui.settings.language_browser": "Idioma deste navegador",
    "ui.settings.language_console": (
        "Idioma do console e do código QR"
    ),
    "ui.settings.language_console_note": (
        "É aplicado à tela do console na próxima vez que você abrir o aplicativo."
    ),
    "ui.settings.theme": "Tema",
    "ui.settings.theme_note": (
        "O tema é aplicado na hora na web e na tela do console na próxima "
        "vez que você abrir o aplicativo."
    ),
    "ui.settings.theme_name.cyberpunk": "Cyberpunk",
    "ui.settings.theme_name.matrix": "Matrix",
    "ui.settings.theme_name.amber_crt": "Amber CRT",
    "ui.settings.theme_name.synthwave": "Synthwave",
    "ui.settings.theme_name.game_boy": "Game Boy",
    "ui.settings.theme_name.knulli": "Knulli",
    "ui.theme.cyberpunk": "Cyberpunk",
    "ui.theme.matrix": "Matrix",
    "ui.theme.amber_crt": "Amber CRT",
    "ui.theme.synthwave": "Synthwave",
    "ui.theme.game_boy": "Game Boy",
    "ui.theme.knulli": "Knulli",
    "ui.settings.security": "Segurança",
    "ui.settings.pin_section": "PIN de acesso",
    "ui.settings.pin_toggle": "Pedir PIN ao abrir o aplicativo",
    "ui.settings.pin_toggle_short": "Pedir PIN ao conectar",
    "ui.settings.pin_off_warning": (
        "O PIN está desativado. Qualquer dispositivo nesta rede pode enviar "
        "arquivos e alterar configurações enquanto o aplicativo estiver aberto."
    ),
    "ui.settings.pin_on_info": (
        "O PIN muda toda vez que você abre o aplicativo e é exibido no console."
    ),
    "ui.settings.pin_off_help": (
        "Desativado: qualquer pessoa na sua rede Wi-Fi pode usar o WebDrop "
        "enquanto o aplicativo estiver aberto no console."
    ),
    "ui.settings.pin_on_help": (
        "Ativado: o console exibe um PIN de 6 dígitos toda vez que você "
        "abre o aplicativo."
    ),
    "ui.settings.pin_enable_warn": (
        "Ao ativar, o console exibirá um PIN de 6 dígitos toda vez que você "
        "abrir o KNULLI WebDrop. Os dispositivos conectados precisarão "
        "digitar o novo PIN na próxima vez."
    ),
    "ui.settings.pin_disable_warn": (
        "Ao desativar, qualquer pessoa na sua rede Wi-Fi poderá abrir o "
        "WebDrop e enviar arquivos sem PIN enquanto o aplicativo estiver "
        "aberto no console."
    ),
    "ui.settings.pin_next_activation": (
        "A alteração é aplicada na próxima vez que você abrir Tools → "
        "KNULLI WebDrop."
    ),
    "ui.settings.pin_enable_confirm": "Ativar PIN",
    "ui.settings.pin_disable_confirm": "Desativar PIN",
    "ui.settings.pin_enabled": "PIN ativado.",
    "ui.settings.pin_disabled": "PIN desativado.",
    "ui.settings.cancel": "Cancelar",
    "ui.settings.confirm": "Confirmar",
    "ui.settings.server": "Servidor",
    "ui.settings.server_status": "Status",
    "ui.settings.server_status_value": (
        "Ativo enquanto o KNULLI WebDrop estiver aberto no console"
    ),
    "ui.settings.port": "Porta",
    "ui.settings.port_note": (
        "A porta é configurada no arquivo de configuração do console. "
        "Reinicie o aplicativo para aplicar as alterações."
    ),
    "ui.settings.server_mode": "Modo",
    "ui.settings.mode_always_on": "Sempre ligado",
    "ui.settings.mode_on_demand": "Sob demanda",
    "ui.settings.idle_timeout": "Desligar após inatividade (minutos)",
    "ui.settings.server_status_label": "Status do servidor",
    "ui.settings.running": "Em execução",
    "ui.settings.stopped": "Parado",
    "ui.settings.stop_server": "Parar servidor",
    "ui.settings.restart_required": (
        "Algumas alterações são aplicadas ao reiniciar o aplicativo."
    ),
    "ui.settings.refresh": "Recarregar lista de jogos",
    "ui.settings.refreshing": "Recarregando...",
    "ui.settings.refresh_done": "Lista de jogos atualizada.",
    "ui.settings.refresh_busy": (
        "Aguarde o envio terminar para recarregar."
    ),
    "ui.settings.session": "Sessão",
    "ui.settings.logout": "Encerrar sessão neste dispositivo",
    "ui.settings.logout_busy": (
        "Aguarde o envio terminar para encerrar a sessão."
    ),
    "ui.settings.logout_done": "Sessão encerrada.",
    "ui.settings.version": "Versão {version}",
    "ui.settings.busy": (
        "Aguarde o envio ou a movimentação terminar"
    ),

    # -- Web UI: offline ---------------------------------------------------
    "ui.offline.title": "Sem conexão com o console",
    "ui.offline.body": (
        "Verifique se o console está ligado e na mesma rede Wi-Fi. Para "
        "ativar o WebDrop, abra Tools → KNULLI WebDrop no console. O "
        "servidor é desligado quando você fecha essa tela."
    ),
    "ui.offline.wifi": "Seu dispositivo não está conectado ao Wi-Fi.",
    "ui.offline.retry": "Tentar novamente",
    "ui.offline.reconnect": "Tentar conectar novamente",
    "ui.offline.retrying": "Verificando conexão...",
    "ui.offline.restored": "Conexão restabelecida.",
    "ui.offline.lost_title": "Conexão com o console perdida.",
    "ui.offline.lost_body": (
        "Se o aplicativo estiver fechado, abra Tools → KNULLI WebDrop no "
        "console novamente."
    ),
    "ui.offline.cannot_reach": "Não foi possível conectar-se ao console.",

    # -- Web UI: notices, errors and live announcements --------------------
    "ui.notice.list_updated": "Lista atualizada",
    "ui.notice.moved": "Movido para {system}.",
    "ui.notice.removed": "{file} removido da lista.",
    "ui.notice.cleared": "Bandeja limpa.",
    "ui.notice.moved_to": "{file} movido para {system}.",
    "ui.notice.system_selected": "{system} selecionado.",
    "ui.error.missing_result": "O servidor não retornou um resultado.",
    "ui.error.unauthorized": "Não autorizado.",
    "ui.error.http": "Erro {status}.",
    "ui.error.network": "Não foi possível conectar-se ao console.",
    "ui.error.server_stopped": (
        "O KNULLI WebDrop não está em execução. Abra Tools → KNULLI WebDrop "
        "no console para iniciá-lo."
    ),
    "ui.error.es_down": (
        "O EmulationStation não respondeu: o jogo aparecerá após uma "
        "nova verificação."
    ),
    "ui.error.offline": "Não foi possível conectar-se ao console.",
    "ui.es.unavailable": (
        "O EmulationStation não respondeu; o jogo aparecerá após atualizar "
        "a lista."
    ),
    "ui.live.lang_changed": "Idioma alterado para português.",
    "ui.live.theme_changed": "Tema {name} aplicado.",
    "ui.live.batch_start": {
        "one": "Enviando {count} arquivo.",
        "other": "Enviando {count} arquivos.",
    },
    "ui.live.batch_done": (
        "Envio concluído: {saved} salvos, {failed} com erro."
    ),
    "ui.live.cleared": "Bandeja limpa.",
    "ui.live.removed": "{file} removido da lista.",
    "ui.live.selected": "{system} selecionado.",
    "ui.live.moved": "{file} movido para {system}.",
    "ui.live.system_applied": {
        "one": "Sistema aplicado a {file} e {count} arquivo vinculado",
        "other": "Sistema aplicado a {file} e {count} arquivos vinculados",
    },
    "ui.live.upload_done": "{file} salvo em {system}",
    "ui.live.conflict": "Conflito em {file}: já existe em {system}",
    "ui.live.upload_failed": "Não foi possível enviar {file}",
    "ui.live.move_failed": "Não foi possível mover {file} para {system}",
    "ui.live.session_started": "Sessão iniciada.",
    "ui.live.session_ended": "Sessão encerrada.",
}
