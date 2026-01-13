#include <iostream>
#include <fstream>
#include <vector>
#include <cstdlib>
#include <ctime>
#include <set>
#include <string>
#include <queue>
#include <algorithm>

using namespace std;

static constexpr int N = 10;
static constexpr char WATER = '~';
static constexpr char HIT = 'X';
static constexpr char MISS = 'O';

struct Move {
    int row;
    int col;
    Move(int r = -1, int c = -1) : row(r), col(c) {}
};

class BattleshipAI {
public:
    vector<vector<char>> ignoredBoard;
    vector<vector<char>> shots;

    set<pair<int, int>> tried;
    set<pair<int, int>> blocked;

    BattleshipAI() {
        ignoredBoard.assign(N, vector<char>(N, WATER));
        shots.assign(N, vector<char>(N, WATER));
    }

    bool isValid(int r, int c) const {
        return r >= 0 && r < N && c >= 0 && c < N;
    }

    void loadFromFile(const string& filename) {
        ifstream in(filename);
        if (!in.is_open()) return;

        for (int i = 0; i < N; i++)
        {
            string line;
            getline(in, line);
            for (int j = 0; j < N && j < (int)line.size(); j++)
            {
                ignoredBoard[i][j] = line[j];
            }
        }

        string dummy;
        getline(in, dummy);

        for (int i = 0; i < N; i++)
        {
            string line;
            getline(in, line);
            for (int j = 0; j < N && j < (int)line.size(); j++)
            {
                shots[i][j] = line[j];
            }
        }
    }

    void initTriedFromShots() {
        tried.clear();
        for (int r = 0; r < N; r++)
        {
            for (int c = 0; c < N; c++)
            {
                if (shots[r][c] == HIT || shots[r][c] == MISS)
                {
                    tried.insert({ r,c });
                }
            }
        }
    }

    vector<pair<int, int>> neighbors4(int r, int c) const {
        static const int dr[4] = { -1, 1, 0, 0 };
        static const int dc[4] = { 0, 0, -1, 1 };
        vector<pair<int, int>> res;
        for (int k = 0; k < 4; k++)
        {
            int nr = r + dr[k];
            int nc = c + dc[k];
            if (isValid(nr, nc)) res.push_back({ nr, nc });
        }
        return res;
    }

    vector<pair<int, int>> neighbors8(int r, int c) const {
        vector<pair<int, int>> res;
        for (int dr = -1; dr <= 1; dr++)
        {
            for (int dc = -1; dc <= 1; dc++)
            {
                if (dr == 0 && dc == 0) continue;
                int nr = r + dr;
                int nc = c + dc;
                if (isValid(nr, nc)) res.push_back({ nr, nc });
            }
        }
        return res;
    }

    struct HitComponent {
        vector<pair<int, int>> cells;
        bool sunk = false;
        bool oriented = false;
        bool horizontal = false;
        int r_fixed = -1;
        int c_fixed = -1;
        int minr = 1e9, maxr = -1e9;
        int minc = 1e9, maxc = -1e9;
    };

    vector<HitComponent> getHitComponents() const {
        vector<HitComponent> comps;
        vector<vector<bool>> vis(N, vector<bool>(N, false));

        for (int sr = 0; sr < N; sr++)
        {
            for (int sc = 0; sc < N; sc++)
            {
                if (shots[sr][sc] != HIT || vis[sr][sc]) continue;

                HitComponent comp;
                queue<pair<int, int>> q;
                q.push({ sr, sc });
                vis[sr][sc] = true;

                while (!q.empty())
                {
                    auto [r, c] = q.front();
                    q.pop();
                    comp.cells.push_back({ r,c });
                    comp.minr = min(comp.minr, r);
                    comp.maxr = max(comp.maxr, r);
                    comp.minc = min(comp.minc, c);
                    comp.maxc = max(comp.maxc, c);

                    for (auto [nr, nc] : neighbors4(r, c))
                    {
                        if (!vis[nr][nc] && shots[nr][nc] == HIT)
                        {
                            vis[nr][nc] = true;
                            q.push({ nr,nc });
                        }
                    }
                }

                if ((int)comp.cells.size() >= 2)
                {
                    bool sameRow = true;
                    bool sameCol = true;
                    int r0 = comp.cells[0].first;
                    int c0 = comp.cells[0].second;
                    for (auto [r, c] : comp.cells)
                    {
                        if (r != r0) sameRow = false;
                        if (c != c0) sameCol = false;
                    }
                    if (sameRow)
                    {
                        comp.oriented = true;
                        comp.horizontal = true;
                        comp.r_fixed = r0;
                    }
                    else if (sameCol)
                    {
                        comp.oriented = true;
                        comp.horizontal = false;
                        comp.c_fixed = c0;
                    }
                }

                comps.push_back(comp);
            }
        }
        return comps;
    }

    bool isProvablySunk(const HitComponent& comp) const {
        if (comp.cells.empty()) return false;

        if (comp.oriented)
        {
            if (comp.horizontal)
            {
                int r = comp.r_fixed;
                int leftC = comp.minc - 1;
                int rightC = comp.maxc + 1;
                bool leftOpen = (leftC >= 0 && shots[r][leftC] == WATER);
                bool rightOpen = (rightC < N && shots[r][rightC] == WATER);
                return !leftOpen && !rightOpen;
            }
            else
            {
                int c = comp.c_fixed;
                int upR = comp.minr - 1;
                int downR = comp.maxr + 1;
                bool upOpen = (upR >= 0 && shots[upR][c] == WATER);
                bool downOpen = (downR < N && shots[downR][c] == WATER);
                return !upOpen && !downOpen;
            }
        }

        if ((int)comp.cells.size() == 1)
        {
            int r = comp.cells[0].first;
            int c = comp.cells[0].second;
            for (auto [nr, nc] : neighbors4(r, c))
            {
                if (shots[nr][nc] == WATER) return false;
            }
            return true;
        }

        return false;
    }

    void recomputeBlockedHard() {
        blocked.clear();

        for (int r = 0; r < N; r++)
        {
            for (int c = 0; c < N; c++)
            {
                if (shots[r][c] != HIT) continue;
                for (auto [nr, nc] : neighbors8(r, c))
                {
                    if (abs(nr - r) == 1 && abs(nc - c) == 1)
                    {
                        if (shots[nr][nc] == WATER) blocked.insert({ nr,nc });
                    }
                }
            }
        }

        auto comps = getHitComponents();
        for (auto& comp : comps)
        {
            if (!isProvablySunk(comp)) continue;

            for (auto [r, c] : comp.cells)
            {
                for (auto [nr, nc] : neighbors8(r, c))
                {
                    if (shots[nr][nc] == WATER) blocked.insert({ nr,nc });
                }
            }
        }

        for (auto it = blocked.begin(); it != blocked.end(); )
        {
            if (tried.count(*it)) it = blocked.erase(it);
            else ++it;
        }
    }

    vector<pair<int, int>> buildTargetCandidatesHard() const {
        vector<pair<int, int>> cand;
        auto comps = getHitComponents();

        for (auto& comp : comps)
        {
            if (isProvablySunk(comp)) continue;

            if (comp.oriented)
            {
                if (comp.horizontal)
                {
                    int r = comp.r_fixed;
                    int leftC = comp.minc - 1;
                    int rightC = comp.maxc + 1;
                    if (leftC >= 0 && shots[r][leftC] == WATER && !blocked.count({ r,leftC })) cand.push_back({ r,leftC });
                    if (rightC < N && shots[r][rightC] == WATER && !blocked.count({ r,rightC })) cand.push_back({ r,rightC });
                }
                else
                {
                    int c = comp.c_fixed;
                    int upR = comp.minr - 1;
                    int downR = comp.maxr + 1;
                    if (upR >= 0 && shots[upR][c] == WATER && !blocked.count({ upR,c })) cand.push_back({ upR,c });
                    if (downR < N && shots[downR][c] == WATER && !blocked.count({ downR,c })) cand.push_back({ downR,c });
                }
            }
            else
            {
                auto [r, c] = comp.cells[0];
                for (auto [nr, nc] : neighbors4(r, c))
                {
                    if (shots[nr][nc] == WATER && !blocked.count({ nr,nc })) cand.push_back({ nr,nc });
                }
            }
        }

        sort(cand.begin(), cand.end());
        cand.erase(unique(cand.begin(), cand.end()), cand.end());
        return cand;
    }

    Move randomFromCandidates(const vector<pair<int, int>>& candidates) const {
        if (candidates.empty()) return Move(-1, -1);
        auto pick = candidates[rand() % candidates.size()];
        return Move(pick.first, pick.second);
    }

    Move getRandomMoveEasy() const {
        vector<pair<int, int>> candidates;
        candidates.reserve(N * N);
        for (int r = 0; r < N; r++)
        {
            for (int c = 0; c < N; c++)
            {
                if (!tried.count({ r,c })) candidates.push_back({ r,c });
            }
        }
        return randomFromCandidates(candidates);
    }

    Move getHuntMoveHard(bool preferParity) const {
        vector<pair<int, int>> candidates;
        candidates.reserve(N * N);
        for (int r = 0; r < N; r++)
        {
            for (int c = 0; c < N; c++)
            {
                if (tried.count({ r,c })) continue;
                if (blocked.count({ r,c })) continue;
                if (preferParity && ((r + c) % 2 != 0)) continue;
                candidates.push_back({ r,c });
            }
        }
        if (candidates.empty() && preferParity)
        {
            return getHuntMoveHard(false);
        }
        return randomFromCandidates(candidates);
    }

    Move getMove(const string& difficulty) {
        initTriedFromShots();

        if (difficulty == "easy")
        {
            return getRandomMoveEasy();
        }

        recomputeBlockedHard();

        auto targets = buildTargetCandidatesHard();
        if (!targets.empty())
        {
            return randomFromCandidates(targets);
        }

        static constexpr double HARD_PARITY_PROB = 0.90;
        bool preferParity = ((double)rand() / (double)RAND_MAX) < HARD_PARITY_PROB;
        return getHuntMoveHard(preferParity);
    }

    void saveMove(const string& filename, const Move& m) const {
        ofstream out(filename);
        if (!out.is_open()) return;
        out << m.row << " " << m.col;
    }
};

int main(int argc, char* argv[]) {
    if (argc < 4) return 1;

    srand(static_cast<unsigned>(time(nullptr)));

    string stateFile = argv[1];
    string moveFile = argv[2];
    string difficulty = argv[3];

    BattleshipAI ai;
    ai.loadFromFile(stateFile);

    Move m = ai.getMove(difficulty);
    ai.saveMove(moveFile, m);

    return 0;
}
