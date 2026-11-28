import random
import time
import tkinter as tk
from tkinter import messagebox, simpledialog


class SnakeGame:
    """
    Implementa o jogo Snake dentro de uma janela tkinter.

    Responsável pela criação da tela de título, controle do jogo, movimento da cobra,
    geração e desenho de maçãs e powerups, e gerenciamento dos scores.
    """

    def __init__(self, master, scores_path):
        self.master = master
        self.scores_path = scores_path
        self.master.title("Space Snake")
        self.master.geometry("400x440")
        self.master.configure(bg="black")

        # Definições de tamanho do jogo
        self.game_width = 400
        self.game_height = (
            400  # Alterado para garantir divisibilidade por 20 (tamanho da célula)
        )
        self.cell_size = 20

        # Criar o canvas exatamente com o tamanho do campo de jogo, sem espaçamento adicional
        self.canvas = tk.Canvas(
            master,
            width=self.game_width,
            height=self.game_height,
            bg="#0a0a2a",
            highlightthickness=0,
        )
        # Força a aplicação das cores escuras após renderização do tema
        self.master.after(100, lambda: self.master.configure(bg="black"))
        self.master.after(100, lambda: self.canvas.configure(bg="#0a0a2a"))
        self.canvas.pack(
            fill="both", expand=False
        )  # Removido expand=True para manter tamanho fixo

        # Variáveis de estado do jogo
        self.snake = [(200, 200), (220, 200), (240, 200)]
        self.direction = "right"
        self.direction_queue = []
        self.apple = self.generate_apple()
        self.score = 0
        self.apples_eaten = 0
        self.game_active = False
        self.game_paused = False
        self.speed = 120  # Velocidade inicial em ms
        self.powerup_active = None
        self.powerup_end_time = 0
        self.active_powerup = None
        self.powerup_spawn_time = 0
        self.powerup_cooldown = 15  # Segundos entre powerups

        # Elementos de UI
        self.score_display = tk.Label(
            self.master,
            text="Pontuação: 0 | Velocidade: 100%",
            bg="black",
            fg="white",
            font=("Arial", 10),
        )
        self.score_display.pack(fill="x", side="bottom", pady=0)

        # Bind de teclas
        self.master.bind("<w>", self.up)
        self.master.bind("<a>", self.left)
        self.master.bind("<s>", self.down)
        self.master.bind("<d>", self.right)
        self.master.bind("<space>", self.toggle_pause)

        # Exibe a tela de título
        self.show_title_screen()

    def show_title_screen(self):
        """
        Exibe a tela de título com estrelas animadas, título e botão para iniciar o jogo.
        """
        self.create_stars()
        self.draw_title()
        self.create_button()
        self.animate_stars()

    def create_stars(self):
        """Cria e posiciona estrelas para a tela de título e armazena suas propriedades para animação."""
        self.stars = []
        for _ in range(100):
            while True:
                x = random.randint(0, 400)
                y = random.randint(0, 420)
                if not (100 <= y <= 150 and 150 <= x <= 250) and not (
                    300 <= y <= 350 and 150 <= x <= 250
                ):
                    break

            size = random.choice([1, 1, 1, 2, 2, 3])
            star = self.canvas.create_oval(
                x, y, x + size, y + size, fill=self.get_star_color(), outline=""
            )
            self.stars.append(
                {
                    "id": star,
                    "timer": random.randint(10, 40),
                    "base_brightness": random.choice([50, 100, 150]),
                }
            )
            self.canvas.lower(star)

    def get_star_color(self, brightness=None):
        brightness = brightness or random.choice([50, 100, 150])
        return f"#{brightness:02x}{brightness:02x}{brightness:02x}"

    def animate_stars(self):
        """Atualiza dinamicamente o brilho das estrelas para efeito de animação."""
        if not self.canvas.winfo_exists():
            return

        for star in self.stars:
            star["timer"] -= 1

            if star["timer"] <= 0:
                new_brightness = star["base_brightness"] + random.randint(-20, 30)
                new_brightness = max(30, min(new_brightness, 180))

                self.canvas.itemconfig(
                    star["id"], fill=self.get_star_color(new_brightness)
                )
                star["timer"] = random.randint(15, 25)

        self.master.after(100, self.animate_stars)

    def draw_title(self):
        """Desenha o título 'SPACE SNAKE' com camadas de cor para um efeito de sombra."""
        text = "SPACE SNAKE"
        layers = [
            {"offset": (2, 2), "color": "#002200"},
            {"offset": (1, 1), "color": "#004400"},
            {"offset": (0, 0), "color": "#00ff00"},
        ]

        for layer in layers:
            self.canvas.create_text(
                200 + layer["offset"][0],
                125 + layer["offset"][1],
                text=text,
                font=("Arial Black", 36, "bold"),
                fill=layer["color"],
                anchor="center",
            )

    def create_button(self):
        """Cria o botão de 'INICIAR JOGO' e associa os eventos de mouse para interação."""
        self.btn_bg = self.canvas.create_rectangle(
            130, 300, 270, 350, fill="#001100", outline="#00ff00", width=2
        )
        self.btn_text = self.canvas.create_text(
            200,
            325,
            text="INICIAR JOGO",
            font=("Arial", 14, "bold"),
            fill="#00ff00",
            anchor="center",
        )

        self.canvas.tag_raise(self.btn_bg)
        self.canvas.tag_raise(self.btn_text)

        self.canvas.tag_bind(
            self.btn_bg,
            "<Enter>",
            lambda e: self.canvas.itemconfig(self.btn_bg, fill="#002200"),
        )
        self.canvas.tag_bind(
            self.btn_bg,
            "<Leave>",
            lambda e: self.canvas.itemconfig(self.btn_bg, fill="#001100"),
        )
        self.canvas.tag_bind(self.btn_bg, "<Button-1>", self.start_game)
        self.canvas.tag_bind(self.btn_text, "<Button-1>", self.start_game)

    def start_game(self, event=None):
        """
        Inicia o jogo, reiniciando variáveis de controle, redesenhando canvas e começando o loop principal.
        """
        self.canvas.delete("all")
        self.game_active = True
        self.game_paused = False
        self.snake = [(200, 200), (220, 200), (240, 200)]
        self.direction = "right"
        self.direction_queue = []
        self.apple = self.generate_apple()
        self.score = 0
        self.apples_eaten = 0
        self.speed = 120
        self.powerup_active = None
        self.draw_stars()
        self.draw_snake()
        self.draw_apple()
        self.update_score_display()
        self.update()

    def draw_stars(self):
        """Desenha estrelas no fundo do canvas com efeito de profundidade."""
        for _ in range(150):  # Aumentado o número de estrelas
            x = random.randint(0, 400)
            y = random.randint(0, 400)
            size = random.randint(1, 3)
            # Criar estrelas com diferentes níveis de brilho para dar sensação de profundidade
            brightness = random.randint(100, 255)
            # Estrelas menores ficam mais escuras para simular distância
            if size == 1:
                brightness = random.randint(100, 180)
            elif size == 3:
                brightness = random.randint(200, 255)

            # Adicionar pequeno brilho ao redor das estrelas maiores
            if size >= 2 and random.random() > 0.7:
                glow_size = size + random.randint(1, 3)
                # Corrigido: Usar int() para converter valores divididos por float para inteiro
                glow_brightness = int(brightness // 2)  # Metade do brilho para o brilho
                self.canvas.create_oval(
                    x - glow_size // 2,
                    y - glow_size // 2,
                    x + size + glow_size // 2,
                    y + size + glow_size // 2,
                    fill="",
                    outline=f"#{glow_brightness:02x}{glow_brightness:02x}{glow_brightness:02x}",
                    width=1,
                )

            self.canvas.create_oval(
                x,
                y,
                x + size,
                y + size,
                fill=f"#{brightness:02x}{brightness:02x}{brightness:02x}",
                outline="",
            )

    def generate_apple(self):
        # Usa as variáveis de dimensão para garantir que a maçã apareça dentro dos limites corretos
        x = random.randint(0, (self.game_width // self.cell_size) - 1) * self.cell_size
        y = random.randint(0, (self.game_height // self.cell_size) - 1) * self.cell_size
        self.planet_color = random.choice(
            [
                ("#0047AB", "#89CFF0", "#00008B"),
                ("#964B00", "#D2691E", "#8B4513"),
                ("#808080", "#A9A9A9", "#696969"),
                ("#8B0000", "#FF4500", "#8B4513"),
            ]
        )
        # Gera crateras fixas para os planetas
        self.apple_craters = []
        for _ in range(3):
            cx = random.randint(x + 2, x + 18)
            cy = random.randint(y + 2, y + 18)
            self.apple_craters.append((cx, cy))
        return (x, y)

    def draw_snake(self):
        self.canvas.delete("snake")

        # Cor base da cobra depende do powerup ativo
        if self.powerup_active == "invincible":
            base_color = "#FFD700"  # Dourado para invencibilidade
            glow_color = "#FFFFA0"  # Brilho amarelo claro
            shadow_color = "#B8860B"  # Sombra dourada escura
        else:
            base_color = "#00CC00"  # Verde vivo
            glow_color = "#80FF80"  # Brilho verde claro
            shadow_color = "#006600"  # Sombra verde escura

        # Desenha cada segmento da cobra
        for i, (x, y) in enumerate(self.snake):
            # Cria um efeito de sombra projetada para profundidade
            offset = 3
            self.canvas.create_rectangle(
                x + offset,
                y + offset,
                x + 20 + offset,
                y + 20 + offset,
                fill="#222222",
                outline="",
                tag="snake",  # type: ignore
            )  # type: ignore

            # Desenha o segmento principal com gradiente simulado
            self.canvas.create_rectangle(
                x,
                y,
                x + 20,
                y + 20,
                fill=base_color,
                outline=shadow_color,
                width=1,
                tag="snake",  # type: ignore
            )  # type: ignore

            # Se for a cabeça da cobra (último elemento)
            if i == len(self.snake) - 1:
                # Olhos da cobra

                # Determina a posição dos olhos baseado na direção
                if self.direction == "right":
                    eyes = [(x + 15, y + 5), (x + 15, y + 15)]
                elif self.direction == "left":
                    eyes = [(x + 5, y + 5), (x + 5, y + 15)]
                elif self.direction == "up":
                    eyes = [(x + 5, y + 5), (x + 15, y + 5)]
                else:  # down
                    eyes = [(x + 5, y + 15), (x + 15, y + 15)]

                # Desenha os olhos
                for ex, ey in eyes:
                    # Contorno preto do olho
                    self.canvas.create_oval(
                        ex - 3,
                        ey - 3,
                        ex + 3,
                        ey + 3,
                        fill="white",
                        outline="black",
                        width=1,
                        tag="snake",  # type: ignore
                    )  # type: ignore
                    # Pupila
                    self.canvas.create_oval(
                        ex - 1,
                        ey - 1,
                        ex + 1,
                        ey + 1,
                        fill="black",
                        outline="",
                        tag="snake",  # type: ignore
                    )  # type: ignore

            # Reflexo superior-esquerdo (efeito de luz)
            if i < len(self.snake) - 1 or self.direction in ["down", "right"]:
                self.canvas.create_polygon(
                    x,
                    y,
                    x + 6,
                    y,
                    x,
                    y + 6,
                    fill=glow_color,
                    outline="",
                    tag="snake",  # type: ignore
                )  # type: ignore

            # Padrão de escamas na cobra (linhas horizontais e verticais)
            if i % 2 == 0:  # Alterna o padrão das escamas
                for j in range(4):
                    self.canvas.create_line(
                        x + 5 * j,
                        y,
                        x + 5 * j,
                        y + 20,
                        fill=shadow_color,
                        width=1,
                        tag="snake",  # type: ignore
                    )  # type: ignore
            else:
                for j in range(4):
                    self.canvas.create_line(
                        x,
                        y + 5 * j,
                        x + 20,
                        y + 5 * j,
                        fill=shadow_color,
                        width=1,
                        tag="snake",  # type: ignore
                    )  # type: ignore

            # Adiciona um detalhe de brilho se for invencível
            if self.powerup_active == "invincible" and random.random() > 0.7:
                sparkle_x = x + random.randint(5, 15)
                sparkle_y = y + random.randint(5, 15)
                self.canvas.create_text(
                    sparkle_x,
                    sparkle_y,
                    text="✦",
                    fill="white",
                    font=("Arial", 8),
                    tag="snake",  # type: ignore
                )  # type: ignore

    def draw_apple(self):
        self.canvas.delete("apple")
        x, y = self.apple
        size = 20
        base, mid, dark = self.planet_color

        # Desenha sombra mais suave com degradê
        for i in range(4, 0, -1):
            alpha = 40 + i * 40  # Transparência simulada com tons de cinza
            shadow_color = f"#{alpha:02x}{alpha:02x}{alpha:02x}"
            offset = i + 2
            self.canvas.create_oval(
                x + offset,
                y + offset,
                x + size + offset - i,
                y + size + offset - i,
                fill=shadow_color,
                outline="",
                tag="apple",  # type: ignore
            )  # type: ignore

        # Base do planeta (círculo principal)
        self.canvas.create_oval(
            x,
            y,
            x + size,
            y + size,
            fill=base,
            outline=dark,
            width=2,
            tag="apple",  # type: ignore
        )  # type: ignore

        # Superfície do planeta (variação de cor)
        self.canvas.create_oval(
            x + 4,
            y + 4,
            x + size - 4,
            y + size - 4,
            fill=mid,
            outline="",
            tag="apple",  # type: ignore
        )  # type: ignore

        # Crateras com efeito de profundidade
        for cx, cy in self.apple_craters:
            crater_size = random.randint(3, 5)
            # Sombra da cratera
            self.canvas.create_oval(
                cx + 1,
                cy + 1,
                cx + crater_size + 1,
                cy + crater_size + 1,
                fill="black",
                outline="",
                width=0,
                tag="apple",  # type: ignore
            )  # type: ignore
            # Cratera
            self.canvas.create_oval(
                cx,
                cy,
                cx + crater_size,
                cy + crater_size,
                fill=dark,
                outline="black",
                width=1,
                tag="apple",  # type: ignore
            )  # type: ignore

        # Reflexo de luz na parte superior (brilho)
        self.canvas.create_arc(
            x + 3,
            y + 3,
            x + size - 3,
            y + size - 3,
            start=20,
            extent=60,
            style=tk.ARC,
            outline="white",
            width=2,
            tag="apple",  # type: ignore
        )  # type: ignore

        # Brilho adicional cintilante
        light_x = x + random.randint(4, 8)
        light_y = y + random.randint(4, 8)
        self.canvas.create_oval(
            light_x,
            light_y,
            light_x + 3,
            light_y + 3,
            fill="white",
            outline="",
            tag="apple",  # type: ignore
        )  # type: ignore

    def update_score_display(self):
        speed_percent = int((120 / self.speed) * 100)
        powerup_text = ""
        if self.powerup_active:
            if self.powerup_active == "bonus_points":
                powerup_text = " | Bônus Coletado!"
            else:
                remaining = int(self.powerup_end_time - time.time())
                powerup_text = f" | {self.powerup_active.capitalize()} ({remaining}s)"

        self.score_display.config(
            text=f"Pontuação: {self.score} | Velocidade: {speed_percent}%{powerup_text}"
        )

    def update(self):
        if not self.game_active or self.game_paused:
            return

        if self.powerup_active and time.time() > self.powerup_end_time:
            self.deactivate_powerup()

        if (
            not self.active_powerup
            and time.time() - self.powerup_spawn_time > self.powerup_cooldown
            and random.random() < 0.3
        ):
            self.spawn_powerup()

        if self.direction_queue:
            new_direction = self.direction_queue.pop(0)
            if (
                new_direction == "up"
                and self.direction != "down"
                or new_direction == "down"
                and self.direction != "up"
                or new_direction == "left"
                and self.direction != "right"
                or new_direction == "right"
                and self.direction != "left"
            ):
                self.direction = new_direction

        head = self.snake[-1]
        new_head = {
            "right": (head[0] + self.cell_size, head[1]),
            "left": (head[0] - self.cell_size, head[1]),
            "up": (head[0], head[1] - self.cell_size),
            "down": (head[0], head[1] + self.cell_size),
        }[self.direction]

        # Implementação do "wrap around" no modo invencível
        if self.powerup_active == "invincible":
            x, y = new_head
            # Ajusta a posição se ultrapassar as bordas usando as variáveis de dimensão
            if x < 0:
                x = self.game_width - self.cell_size
            elif x >= self.game_width:
                x = 0

            if y < 0:
                y = self.game_height - self.cell_size
            elif y >= self.game_height:
                y = 0

            new_head = (x, y)

        self.snake.append(new_head)

        if self.snake[-1] == self.apple:
            self.apples_eaten += 1
            self.score += 10
            self.apple = self.generate_apple()
        else:
            self.snake.pop(0)

        # Verificação de colisão - modificada para o modo invencível
        if not self.powerup_active == "invincible":
            # No modo normal, qualquer colisão causa game over
            # Usa as variáveis de dimensão para verificar os limites
            if (
                self.snake[-1][0] < 0
                or self.snake[-1][0] >= self.game_width
                or self.snake[-1][1] < 0
                or self.snake[-1][1] >= self.game_height
                or self.snake[-1] in self.snake[:-1]
            ):
                self.game_over()
                return
        # Modo invencível - não há verificação de colisão (removida a verificação com o corpo)

        if (
            self.active_powerup
            and (new_head[0], new_head[1]) == self.active_powerup["pos"]
        ):
            self.activate_powerup()

        self.draw_snake()
        self.draw_apple()

        # Desenha o powerup ativo se existir
        if self.active_powerup:
            x, y = self.active_powerup["pos"]
            self.draw_powerup(x, y)

        # Se tiver powerup ativo, adicionar efeitos visuais
        if self.powerup_active == "invincible" and random.random() > 0.8:
            # Adiciona um rastro de partículas para invencibilidade
            x, y = self.snake[-1]
            sparkle_x = x + random.randint(-5, 25)
            sparkle_y = y + random.randint(-5, 25)
            sparkle = self.canvas.create_text(
                sparkle_x,
                sparkle_y,
                text="✦",
                fill="#FFD700",
                font=("Arial", 8),
                tags="effect",
            )
            # Remove o efeito após um tempo
            self.master.after(300, lambda s=sparkle: self.canvas.delete(s))

        elif self.powerup_active == "speed" and random.random() > 0.8:
            # Adiciona um rastro de velocidade
            if len(self.snake) >= 2:
                x, y = self.snake[-2]  # Posição anterior da cabeça
                trail = self.canvas.create_oval(
                    x + 5,
                    y + 5,
                    x + 15,
                    y + 15,
                    fill="#87CEFA",
                    outline="",
                    tags="effect",
                )
                # Desaparece gradualmente
                self.master.after(
                    100, lambda t=trail: self.canvas.itemconfig(t, fill="#ADD8E6")
                )
                self.master.after(200, lambda t=trail: self.canvas.delete(t))

        self.update_score_display()
        self.master.after(self.speed, self.update)

    def spawn_powerup(self):
        types = [
            ("invincible", "gold", 10),
            ("speed", "deep sky blue", 15),
            ("bonus_points", "medium orchid", 0),
        ]
        power_type, color, duration = random.choice(types)

        # Usa as variáveis de dimensão para o posicionamento
        while True:
            x = (
                random.randint(0, (self.game_width // self.cell_size) - 1)
                * self.cell_size
            )
            y = (
                random.randint(0, (self.game_height // self.cell_size) - 1)
                * self.cell_size
            )
            if (x, y) not in self.snake and (x, y) != self.apple:
                break

        self.active_powerup = {
            "type": power_type,
            "pos": (x, y),
            "duration": duration,
            "color": color,
        }
        self.draw_powerup(x, y)
        self.powerup_spawn_time = time.time()

    def draw_powerup(self, x, y):
        self.canvas.delete("powerup")
        power_type = self.active_powerup["type"]
        color = self.active_powerup["color"]

        # Sombra do powerup
        for i in range(3, 0, -1):
            shadow_opacity = 60 + i * 30
            shadow_color = (
                f"#{shadow_opacity:02x}{shadow_opacity:02x}{shadow_opacity:02x}"
            )
            offset = i + 1
            self.canvas.create_oval(
                x + offset,
                y + offset,
                x + 20 + offset - i,
                y + 20 + offset - i,
                fill=shadow_color,
                outline="",
                tags="powerup",
            )

        # Base do powerup
        self.canvas.create_oval(
            x, y, x + 20, y + 20, fill=color, outline="white", width=2, tags="powerup"
        )

        # Adiciona efeito brilhante ao redor
        for i in range(1, 4):
            glow_alpha = 120 - i * 30
            glow_color = (
                color
                if i == 1
                else f"#{glow_alpha:02x}{glow_alpha:02x}{glow_alpha:02x}"
            )

            self.canvas.create_oval(
                x - i * 2,
                y - i * 2,
                x + 20 + i * 2,
                y + 20 + i * 2,
                outline=glow_color,
                width=1,
                dash=(i * 2, i),
                tags="powerup",
            )

        # Adiciona um símbolo diferente para cada tipo de powerup
        symbol = "⚡"  # padrão
        if power_type == "invincible":
            symbol = "★"
        elif power_type == "speed":
            symbol = "⚡"
        elif power_type == "bonus_points":
            symbol = "✱"

        self.canvas.create_text(
            x + 10,
            y + 10,
            text=symbol,
            fill="white",
            font=("Arial", 12, "bold"),
            tags="powerup",
        )

        # Reflexo de luz (efeito 3D)
        self.canvas.create_arc(
            x + 5,
            y + 5,
            x + 15,
            y + 15,
            start=20,
            extent=60,
            style=tk.ARC,
            outline="white",
            width=2,
            tags="powerup",
        )

    def activate_powerup(self):
        power_type = self.active_powerup["type"]
        duration = self.active_powerup["duration"]

        self.powerup_active = power_type
        self.powerup_end_time = (
            time.time() + duration if power_type != "bonus_points" else 0
        )

        if power_type == "speed":
            self.speed = max(50, self.speed - 30)
        elif power_type == "bonus_points":
            self.score += 150
            self.powerup_active = None

        self.canvas.delete("powerup")
        self.active_powerup = None
        self.draw_snake()
        self.update_score_display()

    def deactivate_powerup(self):
        if self.powerup_active == "speed":
            self.speed += 30
        self.powerup_active = None
        self.draw_snake()
        self.update_score_display()

    def toggle_pause(self, event=None):
        if self.game_active:
            self.game_paused = not self.game_paused
            status = "PAUSADO | " if self.game_paused else ""
            self.score_display.config(text=f"{status}Pontuação: {self.score}")
            if not self.game_paused:
                self.update()

    def game_over(self):
        self.game_active = False
        self.canvas.delete("all")

        # Fundo mais detalhado para a tela de fim de jogo
        self.draw_stars()

        # Adiciona um overlay semi-transparente - ajustado para as dimensões do jogo
        self.canvas.create_rectangle(
            0, 0, self.game_width, self.game_height, fill="#000000", stipple="gray50"
        )

        # Título de fim de jogo com efeito de profundidade
        for i in range(3, 0, -1):
            offset = i * 2
            # Corrigido: Usar cálculos de inteiros apenas
            red_value = 100 - i * 30
            color = f"#{red_value:02x}0000"  # Tons de vermelho
            self.canvas.create_text(
                200 + offset,
                150 + offset,
                text="Fim de Jogo!",
                font=("Arial Black", 24),
                fill=color,
            )

        self.canvas.create_text(
            200,
            150,
            text="Fim de Jogo!",
            font=("Arial Black", 24, "bold"),
            fill="#FF3333",
        )

        # Pontuação com efeito de sombra
        self.canvas.create_text(
            202,
            202,
            text=f"Pontuação Final: {self.score}",
            font=("Arial", 16),
            fill="#333333",
        )
        self.canvas.create_text(
            200,
            200,
            text=f"Pontuação Final: {self.score}",
            font=("Arial", 16),
            fill="white",
        )

        if self.is_new_high_score():
            # Destaque para novo recorde
            self.canvas.create_text(
                200,
                230,
                text="NOVO RECORDE!",
                font=("Arial", 14, "bold"),
                fill="#FFD700",
            )
            self.request_player_name()
        else:
            self.show_top_scores()

        # Botão de reinício com estilo 3D
        self.start_button = tk.Button(
            self.master,
            text="🔄 Jogar Novamente",
            command=self.restart_game,
            bg="#1E88E5",
            fg="white",
            font=("Arial", 12, "bold"),
            relief="raised",
            borderwidth=3,
            padx=15,
            pady=8,
            activebackground="#0D47A1",
            activeforeground="white",
        )
        self.start_button.place(relx=0.5, rely=0.9, anchor="center")

    def is_new_high_score(self):
        try:
            with open(self.scores_path, "r") as file:
                scores = [int(line.strip().split(",")[1]) for line in file.readlines()]
        except FileNotFoundError:
            scores = []

        return len(scores) < 3 or self.score > (min(scores) if scores else 0)

    def request_player_name(self):
        name = simpledialog.askstring(
            "Nome do Jogador", "Digite seu nome (máx. 6 caracteres):"
        )
        if not name or name.strip() == "":
            messagebox.showerror("Erro", "Nome inválido! O score não será salvo.")
            self.show_top_scores()
            return
        if len(name) > 6:
            messagebox.showerror("Erro", "Nome deve ter no máximo 6 caracteres!")
            self.request_player_name()
            return
        self.save_score(name)

    def save_score(self, name):
        try:
            with open(self.scores_path, "r") as file:
                scores = [line.strip().split(",") for line in file.readlines()]
        except FileNotFoundError:
            scores = []

        scores.append([name, str(self.score)])
        scores.sort(key=lambda x: int(x[1]), reverse=True)
        scores = scores[:3]

        with open(self.scores_path, "w") as file:
            for entry in scores:
                file.write(f"{entry[0]},{entry[1]}\n")

        self.show_top_scores()

    def show_top_scores(self):
        y_position = 250
        self.canvas.create_text(
            200, y_position, text="Top 3 Scores:", font=("Arial", 16), fill="white"
        )

        try:
            with open(self.scores_path, "r") as file:
                scores = [line.strip().split(",") for line in file.readlines()]

            for i, (name, score) in enumerate(scores[:3]):
                self.canvas.create_text(
                    200,
                    y_position + 30 + (i * 30),
                    text=f"{i + 1}. {name}: {score}",
                    font=("Arial", 14),
                    fill="white",
                )
        except FileNotFoundError:
            self.canvas.create_text(
                200,
                y_position + 30,
                text="Nenhum recorde registrado",
                font=("Arial", 14),
                fill="white",
            )

    def restart_game(self):
        self.start_button.place_forget()
        self.start_game()

    def up(self, event):
        self.direction_queue.append("up")

    def left(self, event):
        self.direction_queue.append("left")

    def down(self, event):
        self.direction_queue.append("down")

    def right(self, event):
        self.direction_queue.append("right")
