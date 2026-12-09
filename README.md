# Coisas da Le

Loja virtual acadêmica desenvolvida com Python e Django. O projeto apresenta catálogo, filtros por categoria, novidades, cadastro e login de usuários, carrinho persistente na sessão, checkout demonstrativo e administração de produtos.

O pagamento é apenas demonstrativo: não há cobrança real, integração com gateway ou armazenamento de dados bancários.

## Funcionalidades

- Catálogo integrado ao banco de dados com produtos ativos e novidades.
- Filtros por categoria e páginas de detalhe do produto.
- Carrinho com adição, atualização, remoção e validação de estoque.
- Cadastro, login, logout e área protegida por autenticação.
- Checkout com dados de entrega e forma de pagamento demonstrativa.
- Persistência de pedidos e itens em uma transação.
- Confirmação vinculada ao usuário que realizou o pedido.
- Administração de produtos com permissões nativas do Django.
- Validação de formulários, upload de imagens limitado a 5 MB e páginas 404/500.
- Interface responsiva, mantendo cores, fontes e estrutura visual existentes.
- Mensagens visuais de sucesso, erro, aviso e validação.

## Tecnologias

- Python 3.13
- Django 6.1
- Pillow
- SQLite
- HTML5 e CSS3

## Pré-requisitos

- Python 3.10 ou superior.
- `pip`.
- Visual Studio Code recomendado.
- Navegador atualizado.

## Instalação no Windows

1. Extraia o projeto e abra a pasta que contém `manage.py`.
2. Abra o terminal integrado.
3. Crie o ambiente virtual:

```powershell
python -m venv venv
```

4. Ative o ambiente virtual:

```powershell
.\venv\Scripts\Activate.ps1
```

Se o PowerShell bloquear scripts, use esta opção apenas na sessão atual:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

5. Instale todas as dependências:

```powershell
python -m pip install -r requirements.txt
```

As principais dependências são Django, Pillow e seus requisitos listados em `requirements.txt`.

## Banco de dados e migrações

Com o ambiente virtual ativo, aplique as migrações:

```powershell
python manage.py migrate
```

Para conferir alterações nos modelos e criar novas migrações:

```powershell
python manage.py makemigrations
python manage.py migrate
```

## Criar superusuário

```powershell
python manage.py createsuperuser
```

Informe usuário, e-mail e senha quando solicitado. O superusuário pode acessar:

- Interface administrativa: `http://127.0.0.1:8000/admin/`
- Gerenciamento de produtos da loja: `http://127.0.0.1:8000/produtos/gerenciar/`

Contas criadas pelo cadastro público são clientes comuns e não recebem acesso administrativo.

## Executar o projeto

```powershell
python manage.py runserver
```

Acesse `http://127.0.0.1:8000/`. Para encerrar, pressione `Ctrl+C`.

## Executar testes

Verifique o projeto:

```powershell
python manage.py check
```

Execute todos os testes:

```powershell
python manage.py test
```

Execute somente os testes da aplicação principal:

```powershell
python manage.py test core
```

## Principais páginas

| Página | Caminho |
|---|---|
| Início | `/` |
| Coleções | `/colecoes/` |
| Novidades | `/novidades/` |
| Contato | `/contato/` |
| Detalhe do produto | `/produto/<id>/` |
| Carrinho | `/carrinho/` |
| Pagamento | `/pagamento/` |
| Confirmação | `/pedido/confirmado/` |
| Login | `/conta/entrar/` |
| Cadastro | `/conta/cadastrar/` |
| Administração Django | `/admin/` |
| Gerenciamento de produtos | `/produtos/gerenciar/` |

## Estrutura

```text
projeto-coisas-da-le/
├── config/                 Configurações e URLs do projeto
├── core/                   Aplicação principal
│   ├── migrations/         Migrações do banco
│   ├── forms.py            Formulários e validações
│   ├── models.py           Produtos, pedidos e itens
│   ├── tests.py            Testes automatizados
│   ├── urls.py             Rotas da aplicação
│   └── views.py            Regras e processamento das páginas
├── static/css/styles.css   Estilos
├── templates/              Templates HTML
├── manage.py               CLI do Django
├── requirements.txt        Dependências
└── README.md               Documentação
```

## Administração de produtos

Os produtos ativos são exibidos nas vitrines. Pelo Admin ou pela área de gerenciamento, é possível cadastrar nome, descrição, tamanho, categoria, preço, estoque, imagem e situação ativa.

O carrinho consulta os dados atuais no banco e impede quantidades acima do estoque. Na confirmação da compra, a disponibilidade é validada novamente dentro de uma transação antes da redução do estoque.

## Arquivos gerados

Não versionar ambiente virtual, banco SQLite local, arquivos de mídia enviados, `__pycache__`, arquivos `.pyc`, logs e arquivos ZIP temporários. Essas regras estão configuradas em `.gitignore`.