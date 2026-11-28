# SuporteApp 

O **SuporteApp** é uma ferramenta projetada para agilizar o atendimento de suporte técnico, permitindo acesso rápido a scripts de texto e automação de abertura de IPs/portas.

## ⚠️ Migração para Versão Web (IMPORTANTE)

O desenvolvimento da versão desktop (Windows `.exe`) foi oficialmente **encerrado na versão 3.6**. O projeto agora é 100% focado na **Versão Web**, que oferece maior compatibilidade, atualizações instantâneas e recursos modernos como o Modo Compacto (Windowed Popup).

### 🌐 Acesse a nova versão oficial aqui:

# [https://dreamerjp.github.io/SuporteApp-Web/](https://dreamerjp.github.io/SuporteApp-Web/)

> **Dica:** Para manter a experiência de aplicativo no PC, acesse o link no Chrome ou Edge, vá em _Três Pontinhos > Salvar e Compartilhar > Instalar como Aplicativo_.

---

## Histórico de Versões (Desktop)

### <h1>Versão 3.6.1 (revisão bônus):</h1>

Revisão geral de manutenção da versão final. Não é uma retomada do desenvolvimento: nenhuma função nova, só correções e organização. Os dados da 3.6 (`config.txt`, `texts.json`, `notepad.json`) abrem sem alteração.

- Fechar a janela salva o bloco de notas.
- As notas não ganham mais uma linha em branco a cada abertura.
- Links do "Sobre" voltaram a abrir.
- Salvar um botão mantém a aba da categoria aberta.
- Categoria digitada ao criar ou editar um botão já vira aba.
- Abas não descem para baixo dos botões ao criar, renomear ou excluir categoria.
- Sem limite de 80 botões: rolagem horizontal quando não cabem na janela.
- Lápis de botões idênticos edita o botão certo.
- Arrastar solta o botão na posição apontada.
- Desfazer (Ctrl+Z) volta um passo por vez.
- Imagem de fundo padrão embutida: não pede mais a imagem quando ela não está ao lado do executável.
- Dados e recordes do jogo sempre na pasta do programa, de onde quer que ele seja aberto.
- Arquivos gravados de forma segura: uma queda no meio não corrompe os dados.
- Atualizador refeito: confere o arquivo baixado e troca o executável sem fechar nada à força.
- Executável com metade do tamanho.

### <h1>Versão 3.6 (Final):</h1>

- Última versão para PC.
- Interface modernizada com `ttkbootstrap`.
- IP Opener nativo e configurável.
- Sistema de abas por categoria.

![SuporteApp3.6](https://github.com/user-attachments/assets/2025a806-b37f-473c-afc2-7c4062177e5f)

### <h1>Versão 1.0:</h1>

![SuporteApp1.0](https://github.com/user-attachments/assets/b29ee307-17d7-41eb-adc0-1ba1038506f3)

---

## Gerar o executável

Python 3.13, no Windows:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
cd Script
..\.venv\Scripts\pyinstaller SuporteApp.spec
```

O executável sai em `Script\dist\SuporteApp.exe`.

## Publicar uma versão nova

1. Atualizar o número da versão em `APP_VERSION` (`Script\SuporteApp.py`) e em `Script\version_info.txt`.
2. Gerar o executável (seção acima).
3. Publicar no GitHub uma versão com a tag `vX.Y.Z` e o `SuporteApp.exe` anexado.
4. Calcular a impressão digital do executável publicado:

   ```
   (Get-FileHash Script\dist\SuporteApp.exe -Algorithm SHA256).Hash.ToLower()
   ```

5. Só depois da versão publicada, atualizar o `version.json` na raiz: `version`, `download_url` e `sha256` (o resultado do passo 4).

Se o `sha256` não bater com o executável publicado, o atualizador recusa o arquivo e o programa continua na versão atual; basta corrigir o `version.json`.
