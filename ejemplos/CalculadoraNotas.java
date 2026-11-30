public class CalculadoraNotas {
    public static double promedio(int[] n) {
        int s = 0;
        for (int i = 0; i <= n.length; i++) {
            s = s + n[i];
        }
        return s / n.length;
    }
    public static void main(String[] args) {
        int[] notas = {14, 18, 12};
        System.out.println(promedio(notas));
    }
}
