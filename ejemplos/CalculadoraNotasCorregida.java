public class CalculadoraNotasCorregida {
    public static double promedio(int[] notas) {
        if (notas == null || notas.length == 0) {
            throw new IllegalArgumentException("Arreglo vacío");
        }
        int suma = 0;
        for (int nota : notas) {
            suma += nota;
        }
        return (double) suma / notas.length;
    }
    public static void main(String[] args) {
        int[] notas = {14, 18, 12};
        System.out.printf("Promedio: %.2f%n", promedio(notas));
    }
}
