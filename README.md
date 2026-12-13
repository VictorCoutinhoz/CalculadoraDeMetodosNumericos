# Calculadora de Métodos Numéricos

A Calculadora de Métodos Numéricos resolve exercícios no navegador e mostra como chegou ao resultado. Você pode acompanhar as contas, consultar a tabela e guardar seus exercícios com anotações.

## Como abrir no Windows

O pacote é para computadores com **Windows 10 ou 11 de 64 bits**. Ele já vem com tudo que precisa para rodar. Depois de receber o ZIP, você pode usar a calculadora sem internet.

1. Clique com o botão direito em **Metodos-Numericos-Windows-x64.zip** e escolha **Extrair tudo**.
2. Entre na pasta **Metodos Numericos** que foi extraída e dê dois cliques em **abrir_interface.bat**. Se o Windows ocultar a extensão, procure por **abrir_interface**.
3. Use a calculadora no navegador. Deixe a janela do terminal aberta enquanto calcula e feche-a quando terminar.

**Se o navegador não abrir sozinho**, copie o endereço inteiro que aparece no terminal e cole na barra de endereços do seu navegador. Use o endereço novo ao reiniciar a calculadora. Ele libera o acesso à sessão local.

## Primeiro cálculo

1. Abra a aba **Exercícios** e selecione o primeiro exercício de **Bisseção**.
2. Confira o enunciado e clique em **Ver resolução**. A terceira aproximação é **0,625**.
3. Abra **Tabela** para ver o resultado de cada passo.

No quadro, use **Próxima linha** para mostrar uma conta por vez. Ao terminar a etapa, avance com **Próxima iteração** ou **Próximo passo**. A resposta aparece quando você escolhe **Ver resultado** ou **Ver resultado final**. Para rever uma etapa, use o seletor no alto do quadro ou clique no número da linha na tabela.

## Guardar e compartilhar seus cálculos

- **Criar um exercício.** Em **Exercícios**, clique em **Novo exercício**. Selecione o método e preencha a função e os valores. Clique em **Salvar exercício**, dê um título e confira o resumo. Use **Mais detalhes** para incluir o enunciado, a categoria, a referência e as anotações.
- **Guardar um contraexemplo.** Você pode salvar uma bisseção sem troca de sinal ou um exercício de Newton com derivada zero no ponto inicial. A calculadora confere os campos e a sintaxe ao salvar. Ao resolver, mostra por que o método não pode prosseguir.
- **Editar ou duplicar.** Em **Meus exercícios**, abra **Editar exercício** para mudar o título ou as anotações. Para alterar a função ou os parâmetros, clique em **Editar cálculo** e depois em **Atualizar exercício**. Use **Salvar cópia** quando quiser preservar o original.
- **Usar a tabela em uma planilha.** Na aba **Tabela**, clique em **Copiar tabela** e cole os valores na planilha.
- **Revisar uma variação.** Ao mudar a função, o formato de entrada ou os parâmetros, confira o enunciado em **Mais detalhes**. Se mantiver o texto anterior, o aviso de variação continua na calculadora e no LaTeX. **Salvar cópia** preserva o texto e o aviso na nova ficha. Para retirar o aviso, reescreva ou apague o enunciado e salve. Fichas sem enunciado ficam sem aviso.
- **Editar em duas abas.** Se outra aba salvar primeiro, a calculadora preserva o texto digitado e bloqueia a gravação desatualizada. Copie o que quiser aproveitar antes de clicar em **Recarregar ficha** e confirmar o descarte do rascunho. A exclusão também exige a revisão atual. Se outra aba excluir a ficha enquanto você prepara uma cópia, **Salvar cópia** guarda o rascunho como um novo exercício. A original continua excluída.
- **Levar a resolução para um documento LaTeX.** Em **Exportar LaTeX**, escolha o conteúdo e clique em **Baixar .tex** para salvar o arquivo ou em **Copiar código** para colar em um editor.

Você pode escolher **Claro**, **Escuro** ou **Doutor** no menu **Tema**.

<details>
<summary>Como atualizar a calculadora ou fazer uma cópia dos exercícios</summary>

Para atualizar, extraia o ZIP novo e abra o **abrir_interface.bat** da nova pasta. Os exercícios salvos continuam disponíveis.

Se uma versão anterior salvou seus exercícios no arquivo `meus_exercicios.json`, copie esse arquivo para a mesma pasta do `abrir_interface.bat` antes de abrir a versão nova. A calculadora importa os itens para o banco SQLite e deixa o arquivo original disponível como cópia.

Para fazer uma cópia de segurança, feche a janela do terminal, abra o Explorador de Arquivos e cole `%LOCALAPPDATA%\MetodosNumericos` na barra de endereços. Copie o arquivo `exercicios.sqlite3` para o local em que deseja guardar a cópia.

</details>

<details>
<summary>Como digitar funções e fórmulas</summary>

Na **Calculadora**, digite uma função como `sqrt(x) - cos(x)` ou escolha o formato **LaTeX** e use `\sqrt{x}-\cos(x)`. Use parênteses para explicitar os argumentos. Por exemplo, `\cos(\pi x)` calcula o cosseno de πx e `\cos(\pi) \cdot x` multiplica o cosseno de π por x. Para escrever uma fórmula dentro de um enunciado, coloque-a entre `$…$` ou em um bloco `\[…\]`.

Para sistemas, escreva uma função por linha e separe as condições iniciais com ponto e vírgula. Nas equações diferenciais, escolha um passo que divida o intervalo em partes iguais. O limite comum é de 5.000 passos. Sistemas grandes e expressões mais complexas têm limites de custo adicionais. Se a calculadora pedir um cálculo menor, divida o intervalo ou reduza o número de passos.

Em Adams–Bashforth, os valores iniciais `w₁`, `w₂` e `w₃` podem vir do Runge–Kutta de quarta ordem, da solução exata `y(t)` ou de valores digitados. Os exercícios 1a, 1b e 1c das notas já abrem com **Solução exata** selecionada. Se mudar a equação, o início do intervalo ou o valor inicial, informe a nova solução ou escolha a inicialização por Runge-Kutta. Ao desfazer a mudança, a solução anterior volta se você ainda não digitou outra. Mudar apenas o fim do intervalo mantém a solução. A calculadora confere a condição inicial e avalia a expressão nos pontos da comparação. Cabe a quem fornece a fórmula verificar se ela satisfaz a equação diferencial.

</details>

## Executar a partir do código-fonte

Os pacotes portáteis publicados ficam na [página de versões do projeto](https://github.com/VictorCoutinhoz/CalculadoraDeMetodosNumericos/releases). As instruções abaixo são para quem quer rodar ou modificar o código.

Use [Python 3.9 ou superior](https://www.python.org/downloads/) com o módulo `sqlite3`. A interface exige um navegador atual. O servidor e os métodos usam a biblioteca padrão do Python. Você pode baixar o [ZIP do código-fonte](https://github.com/VictorCoutinhoz/CalculadoraDeMetodosNumericos/archive/refs/heads/main.zip) ou clonar com o Git.

```sh
git clone https://github.com/VictorCoutinhoz/CalculadoraDeMetodosNumericos.git
cd CalculadoraDeMetodosNumericos
```

| Sistema | Comando |
| --- | --- |
| Windows | `py -3 interface.py` |
| macOS ou Linux | `python3 interface.py` |

No Windows, também é possível usar `abrir_interface.bat`. Se a porta estiver ocupada, acrescente `--porta 8766` ao comando. O argumento `--banco` seleciona um arquivo SQLite alternativo. Em macOS e Linux, a base padrão fica em `$XDG_DATA_HOME/MetodosNumericos` ou `~/.local/share/MetodosNumericos`.

O argumento `--importar-exercicios "caminho/do/meus_exercicios.json"` permite importar os exercícios de uma pasta anterior sem mover o arquivo.

### Usar no terminal

Execute `py -3 main.py` no Windows ou `python3 main.py` no macOS ou Linux. O menu apresenta os oito métodos e imprime as iterações.

### Executar os testes

Na raiz do projeto, execute `python -B -m unittest discover -s tests -v`. Os testes usam bancos temporários. Os testes de navegador são opcionais e ficam marcados como ignorados quando o Playwright não está instalado.

Para incluir a interface, instale o Playwright no ambiente de desenvolvimento com `python -m pip install playwright`. No Windows, os testes usam o Microsoft Edge instalado. Nos demais sistemas, execute também `python -m playwright install chromium`. Repita o comando de testes.

### Gerar o ZIP portátil para distribuição

Com o PowerShell 7 no Windows, execute `pwsh -NoProfile -File scripts/empacotar-windows.ps1`. O script confere o SHA-256 do pacote oficial do Python 3.15.3 e as assinaturas dos binários do Python e do SQLite antes de gerar `dist/Metodos-Numericos-Windows-x64.zip`. A versão de SQLite incluída e verificada é 3.53.4. Use `-PythonZip` para fornecer uma cópia local do runtime oficial e gerar o pacote offline.

## Origem e implementação

O projeto nasceu de um trabalho da disciplina de Métodos Numéricos. A interface foi criada para acompanhar a aplicação dos algoritmos, conferir as contas e consultar as aproximações em cada etapa.

Os métodos e o processamento de expressões usam **Python**. A interface usa **HTML, CSS e JavaScript**, com **MathML** para exibir a notação matemática. O servidor usa `http.server`, escuta apenas em loopback e registra no terminal as requisições da interface. Os exercícios e as observações são armazenados em **SQLite**. O acervo inicial inclui 45 itens adaptados das *Notas de Aula — Métodos Numéricos Aplicados*, de Ranon de Souza Gomes (Macapá, 2026), e três exemplos do projeto.

## Métodos

| Opção | Método |
| :---: | --- |
| 1 | [Bisseção](metodos/bissecao.py) |
| 2 | [Newton](metodos/newton.py) |
| 3 | [Euler](metodos/euler.py) |
| 4 | [Ponto médio](metodos/ponto_medio.py) |
| 5 | [Euler modificado](metodos/euler_modificado.py) |
| 6 | [Runge-Kutta de quarta ordem](metodos/runge_kutta_4ordem.py) |
| 7 | [Runge-Kutta de quarta ordem para sistemas](metodos/runge_kutta_sistemas.py) |
| 8 | [Adams-Bashforth de quarta ordem](metodos/adams_bashforth_4ordem.py) |

**0** encerra o programa.

Expanda um método para ver a ideia, o algoritmo resumido e um exemplo de uso.
Nas EDOs, `w` aproxima `y(t)`, `alfa = y(a)` e `N = (b-a)/h`.

<details>
<summary><strong>1 — Bisseção</strong></summary>

Encontra uma raiz de `f(x) = 0` dividindo o intervalo ao meio. A função deve ser
contínua no intervalo e ter sinais opostos nos extremos, ou uma raiz em um deles.

**Algoritmo resumido**

```text
Se um extremo for raiz, retorne esse extremo.
Repita até o limite de iterações:
    p = a/2 + b/2
    Se f(p) = 0 ou (b-a)/2 < TOL: retorne p
    Se f(a) e f(p) têm sinais opostos: b = p
    Senão: a = p
```

**Como usar:** escolha **1** e informe:

```text
Função: x^3 + 4*x^2 - 10
Intervalo: [1, 2]
Tolerância: 0.002
Máximo de iterações: Enter para usar 1000
```

Resultado: **raiz ≈ 1.365234375**.

</details>

<details>
<summary><strong>2 — Newton</strong></summary>

Encontra uma raiz a partir de um chute, usando a derivada para corrigir cada
aproximação. A derivada é calculada por regras programadas no projeto.
Na interface, clique em **Calcular derivada** para ver `f′(x)` e depois em
**Calcular aproximação** para executar as iterações.

**Algoritmo resumido**

```text
Repita até o limite de iterações:
    Se f(p0) = 0: retorne p0
    Se f'(p0) = 0: informe erro
    p = p0 - f(p0)/f'(p0)
    Se f(p) = 0 ou |p-p0| < TOL: retorne p
    p0 = p
```

**Como usar:** escolha **2** e informe:

```text
Função: x^2 - 2
p0 ou intervalo: 1
Tolerância: 10^-6
Máximo de iterações: Enter para usar 1000
```

Resultado: **raiz ≈ 1.4142135624**. Se informar um intervalo, o programa usa
seu ponto médio como chute; isso não garante que a raiz fique dentro dele.

</details>

<details>
<summary><strong>3 — Euler</strong></summary>

Aproxima a solução de `y' = f(t, y)` usando a inclinação no início de cada passo.

**Algoritmo resumido**

```text
t = a; w = alfa
Para i de 1 até N:
    w = w + h*f(t, w)
    t = a + i*h
```

**Como usar:** escolha **3** e informe:

```text
Função: y - t^2 + 1
Intervalo: [0, 2]
Condição inicial: 0.5
Passo h: 0.2
```

Resultado: **y(2) ≈ 4.8657845**, após 10 passos.

</details>

<details>
<summary><strong>4 — Ponto médio</strong></summary>

É um Runge-Kutta de segunda ordem: estima um valor na metade do passo e usa
a inclinação nesse ponto para avançar.

**Algoritmo resumido**

```text
t = a; w = alfa
Para i de 1 até N:
    k1 = f(t, w)
    k2 = f(t + h/2, w + h*k1/2)
    w = w + h*k2
    t = a + i*h
```

**Como usar:** escolha **4** e informe:

```text
Função: y - t^2 + 1
Intervalo: [0, 2]
Condição inicial: 0.5
Passo h: 0.2
```

Resultado: **y(2) ≈ 5.2903695**, após 10 passos.

</details>

<details>
<summary><strong>5 — Euler modificado</strong></summary>

É um Runge-Kutta de segunda ordem: faz uma previsão com Euler e avança usando
a média das inclinações inicial e prevista no fim do passo.

**Algoritmo resumido**

```text
t = a; w = alfa
Para i de 1 até N:
    k1 = f(t, w)
    k2 = f(t + h, w + h*k1)
    w = w + h*(k1 + k2)/2
    t = a + i*h
```

**Como usar:** escolha **5** e informe:

```text
Função: y - t^2 + 1
Intervalo: [0, 2]
Condição inicial: 0.5
Passo h: 0.2
```

Resultado: **y(2) ≈ 5.2330546**, após 10 passos.

</details>

<details>
<summary><strong>6 — Runge-Kutta de quarta ordem</strong></summary>

Combina quatro inclinações: uma no início, duas no meio e uma no fim do passo.
Os incrementos `k1` a `k4` já incluem o fator `h`.

**Algoritmo resumido**

```text
t = a; w = alfa
Para i de 1 até N:
    k1 = h*f(t, w)
    k2 = h*f(t + h/2, w + k1/2)
    k3 = h*f(t + h/2, w + k2/2)
    k4 = h*f(t + h, w + k3)
    w = w + (k1 + 2*k2 + 2*k3 + k4)/6
    t = a + i*h
```

**Como usar:** escolha **6** e informe:

```text
Função: y - t^2 + 1
Intervalo: [0, 2]
Condição inicial: 0.5
Passo h: 0.2
```

Resultado: **y(2) ≈ 5.3053630**, após 10 passos.

</details>

<details>
<summary><strong>7 — Runge-Kutta de quarta ordem para sistemas</strong></summary>

Resolve simultaneamente `yj' = fj(t, y1, ..., ym)`. Usa um laço para os passos
no tempo e laços para as equações. Todos os componentes de um estágio são
calculados antes do próximo; os incrementos `k1` a `k4` já incluem `h`.

**Algoritmo resumido**

```text
t = a; w = alfa (lista dos valores iniciais)
Para i de 1 até N:
    Para cada equação j: k1[j] = h*fj(t, w)
    Para cada equação j: k2[j] = h*fj(t+h/2, w+k1/2)
    Para cada equação j: k3[j] = h*fj(t+h/2, w+k2/2)
    Para cada equação j: k4[j] = h*fj(t+h, w+k3)
    Para cada equação j:
        w[j] = w[j] + (k1[j]+2*k2[j]+2*k3[j]+k4[j])/6
    t = a+i*h
```

As somas `w+k/2` acima são feitas componente por componente.

**Como usar:** escolha **7** e informe:

```text
Quantidade de equações: 2
Função de y1': y2
Função de y2': -y1
Intervalo: [0, 1]
Condição inicial y1(a): 0
Condição inicial y2(a): 1
Passo h: 0.1
```

Resultado: **y1(1) ≈ 0.8414705**, **y2(1) ≈ 0.5403030**.
A solução exata desse exemplo é `y1(t) = sin(t)`, `y2(t) = cos(t)`.
Use `t`, `y1`, `y2`, etc. nas expressões. A tabela mostra cada variável por passo.

</details>

<details>
<summary><strong>8 — Adams-Bashforth de quarta ordem</strong></summary>

É um método explícito de quatro passos: combina a inclinação atual e as três
anteriores. Precisa de `w0`, `w1`, `w2` e `w3` para começar.

**Algoritmo resumido**

```text
w[0] = alfa
Obtenha w[1], w[2] e w[3]: informados ou calculados com RK4.
t[i] = a + i*h
Para i de 3 até N-1:
    w[i+1] = w[i] + h/24 * (55*f(t[i], w[i]) - 59*f(t[i-1], w[i-1])
                           + 37*f(t[i-2], w[i-2]) - 9*f(t[i-3], w[i-3]))
```

**Como usar:** escolha **8** e informe:

```text
Função: y - t^2 + 1
Intervalo: [0, 2]
Condição inicial: 0.5
Passo h: 0.2
w1,w2,w3: Enter para calcular com RK4
```

Ou informe os três valores separados por vírgulas, correspondentes aos tempos
`a+h`, `a+2h` e `a+3h`. O intervalo deve ter pelo menos quatro passos.

Com os iniciais calculados por RK4: **y(2) ≈ 5.3075082**. O primeiro avanço
por Adams-Bashforth ocorre em `t = 0.8`, com **y(0.8) ≈ 2.1272892**.

</details>

## Dicas de entrada

- Decimais com ponto: `0.25`. Intervalos: `0,2` ou `[0, 2]`.
- Potências: `x^2` ou `x**2`. Tolerância: `10^-4`.
- Funções: `sen(x)`, `cos(x)`, `tan(x)`, `sqrt(x)`, `exp(x)`, `ln(x)` e `abs(x)`. Ângulos em radianos.
- Newton aceita um chute ou intervalo; o intervalo usa o ponto médio como chute.
- Nas EDOs, `h` deve dividir o intervalo em partes iguais. Adams-Bashforth exige pelo menos quatro passos.

## Organização

- **[main.py](main.py)** — menu, entradas e tabelas.
- **[metodos/](metodos/)** — um arquivo para cada algoritmo.
- **[expressoes/](expressoes/)** — leitura de funções e regras de derivação programadas no projeto.
- **[interface.py](interface.py)** — servidor local da interface.
- **[calculadora.py](calculadora.py)** — valida os campos e chama os métodos existentes.
- **[web/](web/)** — interface, prévia matemática, quadro animado e tabelas.
- **[exercicios.py](exercicios.py)** — catálogo SQLite, migrações e cadastro.
- **[dados/catalogo.json](dados/catalogo.json)** — exercícios e enunciados da primeira importação.
- **[scripts/empacotar-windows.ps1](scripts/empacotar-windows.ps1)** — geração do ZIP portátil.
