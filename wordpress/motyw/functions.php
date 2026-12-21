<?php
/**
 * Motyw Małopolskiej Federacji Sportu: style, skrypt, menu, bloki i konfiguracja po imporcie treści.
 *
 * inc/bloki.php        bloki dynamiczne (nagłówek z menu, menu w stopce, nagłówek podstrony, nawigacja wpisów)
 * inc/pliki.php        typ i rozmiar pliku przy linkach do dokumentów
 * inc/konfiguracja.php przycisk „Skonfiguruj stronę” po imporcie treści (strona główna, menu, bezpośrednie odnośniki)
 */

defined( 'ABSPATH' ) || exit;

const MFS_WERSJA = '1.0.0';
const MFS_FONTY  = 'https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..100,400..900&display=swap';

require __DIR__ . '/inc/bloki.php';
require __DIR__ . '/inc/pliki.php';
require __DIR__ . '/inc/konfiguracja.php';

add_action( 'after_setup_theme', 'mfs_ustawienia' );
function mfs_ustawienia() {
	add_theme_support( 'editor-styles' );
	add_editor_style( array( MFS_FONTY, 'assets/css/styles.css', 'assets/css/wordpress.css', 'assets/css/edytor.css' ) );
	register_nav_menus(
		array(
			'glowne' => 'Menu główne (nagłówek)',
			'stopka' => 'Stopka: „Na stronie”',
		)
	);
	// Zajawka strony to tekst pod tytułem (lead) w nagłówku podstrony.
	add_post_type_support( 'page', 'excerpt' );
}

add_action( 'wp_enqueue_scripts', 'mfs_style_i_skrypty' );
function mfs_style_i_skrypty() {
	wp_enqueue_style( 'mfs-fonty', MFS_FONTY, array(), null );
	wp_enqueue_style( 'mfs', get_theme_file_uri( 'assets/css/styles.css' ), array(), MFS_WERSJA );
	wp_enqueue_style( 'mfs-wordpress', get_theme_file_uri( 'assets/css/wordpress.css' ), array( 'mfs' ), MFS_WERSJA );
	wp_enqueue_script(
		'mfs',
		get_theme_file_uri( 'assets/js/main.js' ),
		array(),
		MFS_WERSJA,
		array(
			'in_footer' => true,
			'strategy'  => 'defer',
		)
	);
}

// Przed arkuszami stylów: zapamiętany tryb jasny/ciemny i klasa .js, żeby strona nie mrugała.
add_action( 'wp_head', 'mfs_skrypt_trybu', 1 );
function mfs_skrypt_trybu() {
	echo "<script>(function(d){d.classList.add('js');try{var t=localStorage.getItem('theme');if(t==='light'||t==='dark')d.setAttribute('data-theme',t)}catch(e){}})(document.documentElement)</script>\n";
	echo '<meta name="theme-color" content="#15233b">' . "\n";
	if ( ! has_site_icon() ) {
		printf( '<link rel="icon" href="%s" type="image/svg+xml">' . "\n", esc_url( get_theme_file_uri( 'assets/favicon.svg' ) ) );
	}
}

/**
 * Opis strony dla wyszukiwarek: pole własne „opis” strony albo zajawka wpisu.
 * Pomijany, gdy działa wtyczka SEO, która dodaje własny opis.
 */
add_action( 'wp_head', 'mfs_opis_strony', 2 );
function mfs_opis_strony() {
	if ( defined( 'WPSEO_VERSION' ) || defined( 'RANK_MATH_VERSION' ) || defined( 'AIOSEO_VERSION' ) || defined( 'SEOPRESS_VERSION' ) ) {
		return;
	}
	$opis = '';
	if ( is_singular() ) {
		$post = get_queried_object();
		$opis = get_post_meta( $post->ID, 'opis', true );
		if ( ! $opis && 'post' === $post->post_type ) {
			$opis = $post->post_excerpt;
		}
	} elseif ( is_home() && get_option( 'page_for_posts' ) ) {
		$opis = get_post_meta( (int) get_option( 'page_for_posts' ), 'opis', true );
	}
	if ( $opis ) {
		printf( '<meta name="description" content="%s">' . "\n", esc_attr( wp_strip_all_tags( $opis ) ) );
	}
}

// Dane organizacji dla wyszukiwarek, na stronie głównej.
add_action( 'wp_head', 'mfs_dane_organizacji' );
function mfs_dane_organizacji() {
	if ( ! is_front_page() ) {
		return;
	}
	$dane = array(
		'@context'      => 'https://schema.org',
		'@type'         => 'SportsOrganization',
		'name'          => 'Małopolska Federacja Sportu',
		'alternateName' => array( 'MFS', 'Małopolski Związek Stowarzyszeń Kultury Fizycznej', 'MZSKF' ),
		'url'           => home_url( '/' ),
		'description'   => 'Stowarzyszenie prowadzące szkolenie i współzawodnictwo sportowe dzieci i młodzieży uzdolnionej w województwie małopolskim. Zrzesza okręgowe związki sportowe i kluby.',
		'foundingDate'  => '1999',
		'taxID'         => '675-12-19-067',
		'email'         => 'mfs@mfs.malopolska.pl',
		'telephone'     => '+48 504 244 576',
		'address'       => array(
			'@type'           => 'PostalAddress',
			'streetAddress'   => 'ul. Śląska 5/1',
			'postalCode'      => '30-003',
			'addressLocality' => 'Kraków',
			'addressRegion'   => 'małopolskie',
			'addressCountry'  => 'PL',
		),
		'openingHours'  => 'Mo-Fr 08:00-16:00',
		'areaServed'    => 'Województwo małopolskie',
	);
	echo '<script type="application/ld+json">' . wp_json_encode( $dane, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES ) . "</script>\n";
}

// Style list dokumentów do wyboru w edytorze (blok Lista → Style). Kolor znacznika oznacza program.
add_action( 'init', 'mfs_style_blokow' );
function mfs_style_blokow() {
	$style = array(
		'dokumenty'      => 'Dokumenty',
		'dokumenty-kwm'  => 'Dokumenty – KWM (zielone)',
		'dokumenty-kwj'  => 'Dokumenty – KWJm, KWJ, KWMłd (niebieskie)',
		'dokumenty-ssm'  => 'Dokumenty – SSM (magenta)',
		'dokumenty-rodo' => 'Dokumenty – RODO (żółte)',
	);
	foreach ( $style as $nazwa => $etykieta ) {
		register_block_style(
			'core/list',
			array(
				'name'  => $nazwa,
				'label' => $etykieta,
			)
		);
	}
	register_block_pattern_category( 'mfs', array( 'label' => 'MFS' ) );
}
