import pygame
import math
import random
import json
import os

WIDTH, HEIGHT = 800, 600
BORDER_MARGIN = 20
WHITE = (255, 255, 255)
GREEN = (0, 255, 0)
RED = (255, 0, 0)
BLACK = (0, 0, 0)
BLUE = (0, 255, 255)
PURPLE = (128, 0, 128)
YELLOW = (255, 255, 0)
PINK = (255, 192, 203)
GRAY = (128, 128, 128)
CYAN = (0, 255, 255)
MAGENTA = (255, 0, 255)

SAVE_FILE = "savegame.json"

class Player:
    def __init__(self):
        self.reset()
        self.money = 0
        self.color = GREEN
        self.unlocked_colors = ["#00ff00"]
        self.load_data()
        if "#00ff00" not in self.unlocked_colors:
            self.unlocked_colors.append("#00ff00")
        self.reload_upgrades = 0
        self.extra_proj = 0
        self.burst_count = 1

    def reset(self):
        self.pos = pygame.Vector2(WIDTH // 2, HEIGHT // 2)
        self.speed = 5
        self.last_shot = 0
        self.dash_cooldown = 0
        self.dashing = 0
        self.hp = 20
        self.invuln_timer = 0
        self.flash_timer = 0
        self.burst_tick = 0
        self.burst_queue = 0
        self.burst_target = (0, 0)

    def load_data(self):
        if os.path.exists(SAVE_FILE):
            try:
                with open(SAVE_FILE, "r") as f:
                    data = json.load(f)
                    self.money = data.get("money", 0)
                    self.unlocked_colors = data.get("skins", ["#00ff00"])
                    self.color = pygame.Color(data.get("current_color", "#00ff00"))
            except: pass

    def save_data(self):
        data = {
            "money": self.money,
            "skins": self.unlocked_colors,
            "current_color": '#{:02x}{:02x}{:02x}'.format(int(self.color[0]), int(self.color[1]), int(self.color[2]))
        }
        with open(SAVE_FILE, "w") as f:
            json.dump(data, f)

    def is_invulnerable(self):
        return self.invuln_timer > 0 or self.dashing > 0

    def draw(self, surface):
        if self.is_invulnerable():
            self.flash_timer += 1
            draw_col = WHITE if (self.flash_timer // 3) % 2 == 0 else YELLOW
        else:
            draw_col = self.color
        mouse_pos = pygame.mouse.get_pos()
        angle = math.atan2(mouse_pos[1] - self.pos.y, mouse_pos[0] - self.pos.x)
        p1 = self.pos + pygame.Vector2(15, 0).rotate(math.degrees(angle))
        p2 = self.pos + pygame.Vector2(-10, -10).rotate(math.degrees(angle))
        p3 = self.pos + pygame.Vector2(-10, 10).rotate(math.degrees(angle))
        pygame.draw.polygon(surface, draw_col, [p1, p2, p3])

class Enemy:
    def __init__(self, hp):
        edge = random.randint(0, 3)
        if edge == 0: self.pos = pygame.Vector2(random.randint(0, WIDTH), BORDER_MARGIN + 10)
        elif edge == 1: self.pos = pygame.Vector2(random.randint(0, WIDTH), HEIGHT - BORDER_MARGIN - 10)
        elif edge == 2: self.pos = pygame.Vector2(BORDER_MARGIN + 10, random.randint(0, HEIGHT))
        else: self.pos = pygame.Vector2(WIDTH - BORDER_MARGIN - 10, random.randint(0, HEIGHT))
        self.hp = hp
        self.last_shot = pygame.time.get_ticks() + random.randint(0, 1000)
        self.speed = 2

    def update(self, player_pos):
        dist = self.pos.distance_to(player_pos)
        if dist == 0: return
        dir_to_player = (player_pos - self.pos).normalize()
        if dist > 350: self.pos += dir_to_player * self.speed
        elif dist < 250: self.pos -= dir_to_player * self.speed
        self.pos.x = max(BORDER_MARGIN+15, min(WIDTH-BORDER_MARGIN-15, self.pos.x))
        self.pos.y = max(BORDER_MARGIN+15, min(HEIGHT-BORDER_MARGIN-15, self.pos.y))

class Projectile:
    def __init__(self, pos, target_pos, color, angle_offset=0):
        self.pos = pygame.Vector2(pos)
        diff = (pygame.Vector2(target_pos) - self.pos)
        base_angle = math.atan2(diff.y, diff.x)
        final_angle = base_angle + math.radians(angle_offset)
        self.vel = pygame.Vector2(math.cos(final_angle), math.sin(final_angle)) * 8
        self.color = color

def draw_button(surface, rect_center, text, font, mouse_pos, width=220, height=60, enabled=True):
    rect = pygame.Rect(0, 0, width, height)
    rect.center = rect_center
    hover = rect.collidepoint(mouse_pos) and enabled
    if hover:
        rect.inflate_ip(10, 5)
        pygame.draw.rect(surface, WHITE, rect)
        txt_surf = font.render(text, True, RED)
    else:
        pygame.draw.rect(surface, RED, rect)
        txt_surf = font.render(text, True, WHITE)
    surface.blit(txt_surf, txt_surf.get_rect(center=rect.center))
    return rect, hover

def center_text(surface, text, font, y_pos, color=WHITE):
    txt_surf = font.render(text, True, color)
    rect = txt_surf.get_rect(center=(WIDTH // 2, y_pos))
    surface.blit(txt_surf, rect)

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN | pygame.SCALED)
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("Arial", 18)
    big_font = pygame.font.SysFont("Arial", 64)
    
    state = "MENU"
    stage = 1
    player = Player()
    bullets, enemy_bullets, enemies = [], [], []
    shop_scroll = 0
    math_q, math_a, math_input, current_upgrade_text = "", 0, "", ""
    
    shop_items = [
        ("GREEN", GREEN), ("PINK", PINK), ("RED", RED), ("GRAY", GRAY), 
        ("WHITE", WHITE), ("CYAN", CYAN), ("MAGENTA", MAGENTA), ("YELLOW", YELLOW), ("PURPLE", PURPLE)
    ]

    def spawn_enemies():
        return [Enemy(1 + (stage // 2)) for _ in range(10)]

    def fire_logic(target_pos):
        offsets = [0]
        if player.extra_proj > 0:
            for i in range(1, player.extra_proj + 1):
                offsets.extend([i * 10, i * -10])
        for off in offsets:
            bullets.append(Projectile(player.pos, target_pos, player.color, off))

    running = True
    while running:
        screen.fill(BLACK)
        now = pygame.time.get_ticks()
        mx, my = pygame.mouse.get_pos()
        events = pygame.event.get()

        for event in events:
            if event.type == pygame.QUIT: running = False
            if event.type == pygame.KEYDOWN:
                if state == "GAME" and event.key == pygame.K_ESCAPE: state = "PAUSE"
                elif state == "PAUSE" and event.key == pygame.K_ESCAPE: state = "GAME"
                if state == "MATH":
                    if event.key == pygame.K_BACKSPACE: math_input = math_input[:-1]
                    elif event.key == pygame.K_RETURN:
                        try: user_ans = int(math_input)
                        except: user_ans = -999
                        if user_ans == math_a:
                            upgrades = ["PROJ", "BURST"]
                            if player.reload_upgrades < 7: upgrades.append("RELOAD")
                            choice = random.choice(upgrades)
                            if choice == "RELOAD": player.reload_upgrades += 1; current_upgrade_text = "RELOAD SPEED UP!"
                            elif choice == "PROJ": player.extra_proj += 1; current_upgrade_text = "+2 PROJECTILES!"
                            elif choice == "BURST": player.burst_count += 1; current_upgrade_text = "+1 BURST SHOT!"
                        else: current_upgrade_text = "WRONG"
                        state = "UPGRADE_SHOW"
                    else: math_input += event.unicode
            if state == "SHOP" and event.type == pygame.MOUSEWHEEL: shop_scroll = max(-500, min(0, shop_scroll + event.y * 30))

        if state == "MENU":
            center_text(screen, "GAME", big_font, 100)
            if draw_button(screen, (WIDTH//2, 250), "PLAY", font, (mx, my))[1] and any(e.type == pygame.MOUSEBUTTONDOWN for e in events):
                stage = 1; player.reset(); enemies = spawn_enemies(); bullets, enemy_bullets = [], []; state = "GAME"
            if draw_button(screen, (WIDTH//2, 330), "SHOP", font, (mx, my))[1] and any(e.type == pygame.MOUSEBUTTONDOWN for e in events): state = "SHOP"
            if draw_button(screen, (WIDTH//2, 410), "EXIT", font, (mx, my))[1] and any(e.type == pygame.MOUSEBUTTONDOWN for e in events): running = False

        elif state == "SHOP":
            center_text(screen, f"COINS: {player.money}", font, 50, YELLOW)
            for i, (name, col) in enumerate(shop_items):
                bx, by = WIDTH//2 - 150, 120 + i * 90 + shop_scroll
                hex_col = '#{:02x}{:02x}{:02x}'.format(int(col[0]), int(col[1]), int(col[2]))
                
                is_visible = 80 < by < 520
                
                if is_visible:
                    pygame.draw.rect(screen, col, (bx, by, 60, 40))
                    screen.blit(font.render(name, True, WHITE), (bx + 70, by + 10))
                    
                    if hex_col not in player.unlocked_colors:
                        _, h_buy = draw_button(screen, (bx + 230, by + 20), "BUY (100 C)", font, (mx, my), 120, 40, enabled=is_visible)
                        if h_buy and any(e.type == pygame.MOUSEBUTTONDOWN for e in events):
                            if player.money >= 100:
                                player.money -= 100
                                player.unlocked_colors.append(hex_col)
                                player.save_data()
                    else:
                        active = (list(player.color)[:3] == list(col)[:3])
                        btn_txt = "ACTIVE" if active else "SELECT"
                        _, h_sel = draw_button(screen, (bx + 230, by + 20), btn_txt, font, (mx, my), 120, 40, enabled=is_visible)
                        if h_sel and any(e.type == pygame.MOUSEBUTTONDOWN for e in events):
                            player.color = col
                            player.save_data()

            if draw_button(screen, (WIDTH//2, 560), "BACK", font, (mx, my))[1] and any(e.type == pygame.MOUSEBUTTONDOWN for e in events): state = "MENU"

        elif state == "GAME":
            pygame.draw.rect(screen, WHITE, (BORDER_MARGIN, BORDER_MARGIN, WIDTH-BORDER_MARGIN*2, HEIGHT-BORDER_MARGIN*2), 3)
            keys = pygame.key.get_pressed()
            move = pygame.Vector2(keys[pygame.K_d]-keys[pygame.K_a], keys[pygame.K_s]-keys[pygame.K_w])
            if keys[pygame.K_LSHIFT] and now > player.dash_cooldown: player.dashing = 15; player.dash_cooldown = now + 800
            spd = player.speed * 3 if player.dashing > 0 else player.speed
            if move.length() > 0: player.pos += move.normalize() * spd
            player.pos.x = max(BORDER_MARGIN+15, min(WIDTH-BORDER_MARGIN-15, player.pos.x))
            player.pos.y = max(BORDER_MARGIN+15, min(HEIGHT-BORDER_MARGIN-15, player.pos.y))
            if player.dashing > 0: player.dashing -= 1
            if player.invuln_timer > 0: player.invuln_timer -= 1
            
            reload_time = max(100, 700 - (player.reload_upgrades * 100))
            if pygame.mouse.get_pressed()[0] and now - player.last_shot > reload_time:
                player.burst_queue = player.burst_count; player.burst_target = (mx, my); player.last_shot = now
            if player.burst_queue > 0 and now - player.burst_tick > 100:
                fire_logic(player.burst_target); player.burst_queue -= 1; player.burst_tick = now

            for e in enemies[:]:
                e.update(player.pos)
                pygame.draw.rect(screen, RED, (e.pos.x-10, e.pos.y-10, 20, 20))
                if now - e.last_shot > 1500: enemy_bullets.append(Projectile(e.pos, player.pos, RED)); e.last_shot = now
                for b in bullets[:]:
                    if (b.pos - e.pos).length() < 20:
                        e.hp -= 1
                        if b in bullets: bullets.remove(b)
                        if e.hp <= 0: 
                            player.money += 1; player.save_data()
                            if e in enemies: enemies.remove(e)

            for eb in enemy_bullets[:]:
                eb.pos += eb.vel
                pygame.draw.circle(screen, RED, (int(eb.pos.x), int(eb.pos.y)), 4)
                if (player.pos - eb.pos).length() < 18 and not player.is_invulnerable():
                    player.hp -= 1; player.invuln_timer = 120; enemy_bullets.remove(eb)
                elif not screen.get_rect().collidepoint(eb.pos): enemy_bullets.remove(eb)

            for b in bullets[:]:
                b.pos += b.vel
                pygame.draw.circle(screen, b.color, (int(b.pos.x), int(b.pos.y)), 4)
                if not screen.get_rect().collidepoint(b.pos): bullets.remove(b)

            screen.blit(font.render(f"HP: {player.hp} | Coins: {player.money} | Stage: {stage}", True, WHITE), (35, 35))
            if player.hp <= 0: state = "DEATH"
            if not enemies:
                pygame.draw.rect(screen, BLUE, (WIDTH//2-50, BORDER_MARGIN, 100, 10))
                if player.pos.y < BORDER_MARGIN + 20:
                    a, b = random.randint(0, 100), random.randint(0, 100)
                    math_q, math_a, math_input, state = f"{a} + {b} = ?", a + b, "", "MATH"
            player.draw(screen)

        elif state == "MATH":
            center_text(screen, "SOLVE TO UPGRADE", big_font, 150)
            center_text(screen, math_q, big_font, 250, YELLOW)
            center_text(screen, math_input, big_font, 350, GREEN)

        elif state == "UPGRADE_SHOW":
            center_text(screen, current_upgrade_text, big_font, 250)
            if draw_button(screen, (WIDTH//2, 400), "CONTINUE", font, (mx, my))[1] and any(e.type == pygame.MOUSEBUTTONDOWN for e in events):
                stage += 1; enemies = spawn_enemies(); player.pos = pygame.Vector2(WIDTH//2, HEIGHT//2); bullets, enemy_bullets = [], []; state = "GAME"

        elif state == "PAUSE" or state == "DEATH":
            title = "PAUSED" if state == "PAUSE" else "YOU DIED"
            center_text(screen, title, big_font, 150, RED)
            b_text = "RESUME" if state == "PAUSE" else "RESTART"
            if draw_button(screen, (WIDTH//2, 280), b_text, font, (mx, my))[1] and any(e.type == pygame.MOUSEBUTTONDOWN for e in events):
                if state == "DEATH": stage = 1; player.reset(); enemies = spawn_enemies(); bullets, enemy_bullets = [], []
                state = "GAME"
            if draw_button(screen, (WIDTH//2, 350), "MAIN MENU", font, (mx, my))[1] and any(e.type == pygame.MOUSEBUTTONDOWN for e in events): state = "MENU"
            if draw_button(screen, (WIDTH//2, 420), "EXIT", font, (mx, my))[1] and any(e.type == pygame.MOUSEBUTTONDOWN for e in events): running = False

        pygame.display.flip()
        clock.tick(60)
    pygame.quit()

if __name__ == "__main__": main()